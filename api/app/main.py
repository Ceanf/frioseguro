"""API de ingesta de FríoSeguro.

- Se suscribe al broker MQTT y guarda cada lectura de los sensores.
- Detecta temperaturas fuera de rango y abre/cierra incidentes.
- Pide el diagnóstico al servicio de IA y la alerta al bot RPA.
- Expone endpoints REST para el dashboard y el reporte.
"""
import json
import os
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import paho.mqtt.client as mqtt
import requests
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select

from .db import Incidente, Lectura, SessionLocal, ahora, init_db
from .logic import decidir_incidente, estado_semaforo, fuera_de_rango, validar_lectura

TEMP_MIN = float(os.getenv("TEMP_MIN", 2))
TEMP_MAX = float(os.getenv("TEMP_MAX", 8))
MQTT_HOST = os.getenv("MQTT_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_PORT", 1883))
AI_URL = os.getenv("AI_URL", "http://localhost:8001")
RPA_URL = os.getenv("RPA_URL", "http://localhost:8002")

TOPIC_LECTURAS = "frioseguro/refrigeradoras/+"
TOPIC_CONTROL = "frioseguro/control/falla"

lock = threading.Lock()
en_proceso: set[int] = set()  # incidentes con diagnóstico en curso
REDIAG_GRADOS = 2.0     # re-diagnosticar si sube 2 °C más...
REDIAG_MINUTOS = 10     # ...o cada 10 minutos
mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="frioseguro-api")


# ----------------------------------------------------------------- serialización
def lectura_dict(l: Lectura) -> dict:
    return {"refrigeradora": l.refrigeradora, "nombre": l.nombre, "temperatura": l.temperatura,
            "humedad": l.humedad, "ts": l.ts.isoformat()}


def _utc(dt):
    """SQLite devuelve fechas sin zona horaria; PostgreSQL con zona. Se normaliza a UTC."""
    return dt.replace(tzinfo=timezone.utc) if dt is not None and dt.tzinfo is None else dt


def incidente_dict(i: Incidente) -> dict:
    fin = _utc(i.fin) or ahora()
    return {"id": i.id, "refrigeradora": i.refrigeradora, "nombre": i.nombre,
            "inicio": i.inicio.isoformat(), "fin": i.fin.isoformat() if i.fin else None,
            "minutos": round((fin - _utc(i.inicio)).total_seconds() / 60, 1),
            "temp_max": i.temp_max, "temp_min": i.temp_min, "estado": i.estado,
            "diagnostico": i.diagnostico}


# ----------------------------------------------------------------- incidentes
def diagnosticar_y_alertar(incidente_id: int):
    """Corre en un hilo aparte: pide diagnóstico a la IA y envía la alerta (RPA).

    Se llama al abrir el incidente y otra vez si empeora. Solo se envía una nueva
    alerta si cambió el nivel de riesgo.
    """
    try:
        _diagnosticar_y_alertar(incidente_id)
    finally:
        en_proceso.discard(incidente_id)


def _diagnosticar_y_alertar(incidente_id: int):
    with SessionLocal() as s:
        inc = s.get(Incidente, incidente_id)
        previo = (inc.diagnostico or {}).get("nivel_riesgo")
        minutos = round((ahora() - _utc(inc.inicio)).total_seconds() / 60, 1)
        desde = inc.inicio - timedelta(minutes=10)
        lecturas = s.scalars(select(Lectura).where(Lectura.refrigeradora == inc.refrigeradora,
                                                   Lectura.ts >= desde).order_by(Lectura.ts)).all()
        payload = {"refrigeradora": inc.refrigeradora, "nombre": inc.nombre,
                   "temp_min": TEMP_MIN, "temp_max": TEMP_MAX, "minutos_incidente": minutos,
                   "lecturas": [{"ts": l.ts.isoformat(), "temperatura": l.temperatura} for l in lecturas[-30:]]}
        try:
            r = requests.post(f"{AI_URL}/diagnosticar", json=payload, timeout=60)
            r.raise_for_status()
            diag = r.json()
        except Exception as e:
            print(f"[api] Servicio de IA no disponible: {e}")
            diag = {"causa_probable": "Sin diagnóstico (servicio de IA no disponible)",
                    "nivel_riesgo": "medio", "acciones": ["Revisar la refrigeradora manualmente"]}
        ultima = lecturas[-1].temperatura if lecturas else inc.temp_max
        diag["_temp"], diag["_ts"] = ultima, ahora().isoformat()  # para saber cuándo re-diagnosticar
        inc.diagnostico = diag
        s.commit()
        datos = incidente_dict(inc)
    if previo is not None and previo == diag.get("nivel_riesgo"):
        return  # el riesgo no cambió: no se repite la alerta
    datos["actualizacion"] = previo is not None
    try:
        requests.post(f"{RPA_URL}/alerta", json=datos, timeout=30)
    except Exception as e:
        print(f"[api] Bot RPA no disponible: {e}")


def requiere_rediagnostico(inc: Incidente, temp: float) -> bool:
    d = inc.diagnostico
    if not d or "_ts" not in d or inc.id in en_proceso:
        return False
    desde = (ahora() - datetime.fromisoformat(d["_ts"])).total_seconds() / 60
    return abs(temp - d.get("_temp", temp)) >= REDIAG_GRADOS or desde >= REDIAG_MINUTOS


def procesar_lectura(data: dict):
    """Guarda la lectura y aplica la regla de incidentes."""
    lec = validar_lectura(data)
    fuera = fuera_de_rango(lec["temperatura"], TEMP_MIN, TEMP_MAX)
    nuevo_id = None
    with lock, SessionLocal() as s:
        s.add(Lectura(**lec))
        abierto = s.scalars(select(Incidente).where(Incidente.refrigeradora == lec["refrigeradora"],
                                                    Incidente.estado == "abierto")).first()
        accion = decidir_incidente(fuera, abierto is not None)
        t = lec["temperatura"]
        if accion == "abrir":
            inc = Incidente(refrigeradora=lec["refrigeradora"], nombre=lec["nombre"], temp_max=t, temp_min=t)
            s.add(inc)
            s.flush()
            nuevo_id = inc.id
            print(f"[api] INCIDENTE abierto en {lec['refrigeradora']}: {t} °C")
        elif abierto is not None:
            abierto.temp_max = max(abierto.temp_max, t)
            abierto.temp_min = min(abierto.temp_min, t)
            if accion == "cerrar":
                abierto.estado, abierto.fin = "cerrado", ahora()
                print(f"[api] Incidente cerrado en {lec['refrigeradora']}")
            elif requiere_rediagnostico(abierto, t):
                nuevo_id = abierto.id
                print(f"[api] Incidente en {lec['refrigeradora']} empeoró ({t} °C): nuevo diagnóstico")
        s.commit()
    if nuevo_id and nuevo_id not in en_proceso:
        en_proceso.add(nuevo_id)
        threading.Thread(target=diagnosticar_y_alertar, args=(nuevo_id,), daemon=True).start()


# ----------------------------------------------------------------- MQTT
def on_connect(client, userdata, flags, reason_code, properties):
    print(f"[api] Conectado a MQTT ({reason_code}); suscrito a {TOPIC_LECTURAS}")
    client.subscribe(TOPIC_LECTURAS)


def on_message(client, userdata, msg):
    try:
        procesar_lectura(json.loads(msg.payload))
    except Exception as e:
        print(f"[api] Lectura descartada ({msg.topic}): {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    mqtt_client.on_connect = on_connect
    mqtt_client.on_message = on_message
    mqtt_client.connect_async(MQTT_HOST, MQTT_PORT)
    mqtt_client.loop_start()
    yield
    mqtt_client.loop_stop()


app = FastAPI(title="FríoSeguro API", version="1.0", lifespan=lifespan)


# ----------------------------------------------------------------- endpoints
@app.get("/health")
def health():
    return {"status": "ok", "mqtt": mqtt_client.is_connected(), "rango": [TEMP_MIN, TEMP_MAX]}


@app.get("/refrigeradoras")
def refrigeradoras():
    """Última lectura, semáforo e incidente abierto de cada refrigeradora."""
    with SessionLocal() as s:
        ult = (select(Lectura.refrigeradora, func.max(Lectura.id).label("mid"))
               .group_by(Lectura.refrigeradora).subquery())
        lecturas = s.scalars(select(Lectura).join(ult, Lectura.id == ult.c.mid)
                             .order_by(Lectura.refrigeradora)).all()
        abiertos = {i.refrigeradora: incidente_dict(i) for i in
                    s.scalars(select(Incidente).where(Incidente.estado == "abierto"))}
        return [{**lectura_dict(l), "estado": estado_semaforo(l.temperatura, TEMP_MIN, TEMP_MAX),
                 "incidente": abiertos.get(l.refrigeradora)} for l in lecturas]


@app.get("/lecturas")
def lecturas(minutos: int = 30, refrigeradora: str | None = None):
    with SessionLocal() as s:
        q = select(Lectura).where(Lectura.ts >= ahora() - timedelta(minutes=minutos))
        if refrigeradora:
            q = q.where(Lectura.refrigeradora == refrigeradora)
        return [lectura_dict(l) for l in s.scalars(q.order_by(Lectura.ts))]


@app.get("/incidentes")
def incidentes(limite: int = 50, horas: int | None = None):
    with SessionLocal() as s:
        q = select(Incidente)
        if horas:
            q = q.where(Incidente.inicio >= ahora() - timedelta(hours=horas))
        return [incidente_dict(i) for i in s.scalars(q.order_by(Incidente.inicio.desc()).limit(limite))]


@app.get("/resumen")
def resumen(horas: int = 24):
    """Estadísticas por refrigeradora: base del reporte diario y del chat con IA."""
    desde = ahora() - timedelta(hours=horas)
    with SessionLocal() as s:
        stats = s.execute(select(Lectura.refrigeradora, func.max(Lectura.nombre), func.count(),
                                 func.min(Lectura.temperatura), func.max(Lectura.temperatura),
                                 func.avg(Lectura.temperatura))
                          .where(Lectura.ts >= desde).group_by(Lectura.refrigeradora)
                          .order_by(Lectura.refrigeradora)).all()
        n_inc = dict(s.execute(select(Incidente.refrigeradora, func.count())
                               .where(Incidente.inicio >= desde).group_by(Incidente.refrigeradora)).all())
    return {"horas": horas, "rango": [TEMP_MIN, TEMP_MAX], "refrigeradoras": [
        {"refrigeradora": r, "nombre": n, "lecturas": c, "temp_min": round(mn, 2), "temp_max": round(mx, 2),
         "temp_promedio": round(av, 2), "incidentes": n_inc.get(r, 0)} for r, n, c, mn, mx, av in stats]}


class Falla(BaseModel):
    refrigeradora: str
    activar: bool = True


@app.post("/simular/falla")
def simular_falla(f: Falla):
    """Para la demo: ordena al simulador IoT subir (o normalizar) la temperatura."""
    if not mqtt_client.is_connected():
        raise HTTPException(503, "Broker MQTT no disponible")
    mqtt_client.publish(TOPIC_CONTROL, json.dumps(f.model_dump()))
    return {"ok": True, **f.model_dump()}
