"""Bot RPA de FríoSeguro.

Automatiza dos tareas repetitivas:
1. Enviar la alerta de cada incidente (con el diagnóstico de la IA) por Telegram.
2. Generar y enviar el reporte diario en PDF a las 07:00 (hora de Lima).
En MODO DEMO (sin token de Telegram) todo se guarda en la carpeta /reportes.
"""
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse

from .reporte import generar_pdf

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
API_URL = os.getenv("API_URL", "http://localhost:8000")
CARPETA = os.getenv("REPORTES_DIR", "./reportes")
LOG_ALERTAS = os.path.join(CARPETA, "alertas.jsonl")
LIMA = ZoneInfo("America/Lima")
os.makedirs(CARPETA, exist_ok=True)

EMOJI = {"alto": "🔴", "medio": "🟠", "bajo": "🟡"}


def telegram(metodo: str, **kwargs) -> bool:
    if not (TOKEN and CHAT_ID):
        return False
    try:
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/{metodo}",
                          data={"chat_id": CHAT_ID, **kwargs.pop("data", {})}, timeout=30, **kwargs)
        r.raise_for_status()
        return True
    except Exception as e:
        print(f"[rpa] Error enviando a Telegram: {e}")
        return False


def formatear_alerta(inc: dict) -> str:
    d = inc.get("diagnostico") or {}
    riesgo = d.get("nivel_riesgo", "medio")
    hora = datetime.fromisoformat(inc["inicio"]).astimezone(LIMA)
    acciones = "\n".join(f"{n}. {a}" for n, a in enumerate(d.get("acciones", []), 1))
    titulo = "ACTUALIZACIÓN: EL INCIDENTE EMPEORÓ" if inc.get("actualizacion") else "ALERTA CADENA DE FRÍO"
    return (f"{EMOJI.get(riesgo, '🔴')} {titulo}\n"
            f"Refrigeradora: {inc.get('nombre') or inc['refrigeradora']}\n"
            f"Hora: {hora:%d/%m/%Y %H:%M}\n"
            f"Temperatura máx.: {inc.get('temp_max')} °C · {inc.get('minutos')} min fuera de rango\n"
            f"Riesgo: {riesgo.upper()}\n\n"
            f"Causa probable: {d.get('causa_probable', '-')}\n\n"
            f"Acciones:\n{acciones}\n\n"
            f"Diagnóstico: {d.get('fuente', 'IA')}")


def generar_reporte() -> str:
    resumen = requests.get(f"{API_URL}/resumen", params={"horas": 24}, timeout=20).json()
    incidentes = requests.get(f"{API_URL}/incidentes", params={"horas": 24}, timeout=20).json()
    nombre = f"reporte_{datetime.now(LIMA):%Y-%m-%d_%H%M}.pdf"
    ruta = generar_pdf(os.path.join(CARPETA, nombre), resumen, incidentes)
    with open(ruta, "rb") as f:
        enviado = telegram("sendDocument", files={"document": (nombre, f, "application/pdf")},
                           data={"caption": "Reporte diario FríoSeguro"})
    print(f"[rpa] Reporte generado: {nombre} ({'enviado por Telegram' if enviado else 'guardado localmente'})")
    return nombre


def tarea_diaria():
    try:
        generar_reporte()
    except Exception as e:
        print(f"[rpa] No se pudo generar el reporte diario: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    sched = BackgroundScheduler(timezone=LIMA)
    sched.add_job(tarea_diaria, "cron", hour=7, minute=0, id="reporte_diario")
    sched.start()
    print(f"[rpa] Reporte diario programado a las 07:00 (Lima). Telegram: {'activo' if TOKEN else 'modo demo'}")
    yield
    sched.shutdown()


app = FastAPI(title="FríoSeguro Bot RPA", version="1.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok", "telegram": bool(TOKEN and CHAT_ID)}


@app.post("/alerta")
def alerta(inc: dict):
    texto = formatear_alerta(inc)
    enviado = telegram("sendMessage", data={"text": texto})
    registro = {"ts": datetime.now(LIMA).isoformat(), "enviado_telegram": enviado, "texto": texto,
                "refrigeradora": inc.get("refrigeradora")}
    with open(LOG_ALERTAS, "a", encoding="utf-8") as f:
        f.write(json.dumps(registro, ensure_ascii=False) + "\n")
    print(f"[rpa] Alerta {'enviada' if enviado else 'registrada (modo demo)'}:\n{texto}")
    return registro


@app.get("/alertas")
def alertas(limite: int = 20):
    if not os.path.exists(LOG_ALERTAS):
        return []
    with open(LOG_ALERTAS, encoding="utf-8") as f:
        filas = [json.loads(l) for l in f if l.strip()]
    return filas[-limite:][::-1]


@app.post("/reporte/generar")
def reporte_ahora():
    try:
        return {"archivo": generar_reporte()}
    except Exception as e:
        raise HTTPException(503, f"No se pudo generar el reporte: {e}")


@app.get("/reportes/{nombre}")
def descargar(nombre: str):
    ruta = os.path.join(CARPETA, os.path.basename(nombre))
    if not os.path.exists(ruta):
        raise HTTPException(404, "Reporte no encontrado")
    return FileResponse(ruta, media_type="application/pdf", filename=os.path.basename(ruta))
