"""Servicio de IA de FríoSeguro: diagnóstico de incidentes y chat con los datos (OpenAI)."""
import json
import os

import requests
from fastapi import FastAPI
from pydantic import BaseModel

from .fallback import chat_reglas, diagnostico_reglas
from .prompts import PLANTILLA_CHAT, PLANTILLA_DIAGNOSTICO, SISTEMA_CHAT, SISTEMA_DIAGNOSTICO

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
API_URL = os.getenv("API_URL", "http://localhost:8000")

cliente = None
if OPENAI_API_KEY:
    from openai import OpenAI
    cliente = OpenAI(api_key=OPENAI_API_KEY)

app = FastAPI(title="FríoSeguro IA", version="1.0")


class PedidoDiagnostico(BaseModel):
    refrigeradora: str
    nombre: str | None = None
    temp_min: float = 2
    temp_max: float = 8
    lecturas: list[dict]
    minutos_incidente: float | None = None


class PedidoChat(BaseModel):
    pregunta: str


@app.get("/health")
def health():
    return {"status": "ok", "modo": "openai" if cliente else "demo", "modelo": OPENAI_MODEL}


@app.post("/diagnosticar")
def diagnosticar(p: PedidoDiagnostico):
    if cliente:
        lecturas = "\n".join(f"{l['ts'][11:19]}  {l['temperatura']}" for l in p.lecturas)
        prompt = PLANTILLA_DIAGNOSTICO.format(nombre=p.nombre or p.refrigeradora, refrigeradora=p.refrigeradora,
                                              temp_min=p.temp_min, temp_max=p.temp_max, lecturas=lecturas,
                                              minutos=p.minutos_incidente or 0)
        try:
            r = cliente.chat.completions.create(
                model=OPENAI_MODEL, temperature=0.2,
                response_format={"type": "json_object"},
                messages=[{"role": "system", "content": SISTEMA_DIAGNOSTICO},
                          {"role": "user", "content": prompt}])
            data = json.loads(r.choices[0].message.content)
            data["fuente"] = f"OpenAI {OPENAI_MODEL}"
            return data
        except Exception as e:
            print(f"[ia] Error con OpenAI, se usa el modo demo: {e}")
    return diagnostico_reglas(p.lecturas, p.temp_min, p.temp_max, p.minutos_incidente)


@app.post("/chat")
def chat(p: PedidoChat):
    """Responde preguntas en lenguaje natural usando datos reales de la API."""
    try:
        contexto = {"resumen": requests.get(f"{API_URL}/resumen", timeout=10).json(),
                    "incidentes_recientes": requests.get(f"{API_URL}/incidentes", params={"limite": 10},
                                                         timeout=10).json()}
    except Exception as e:
        return {"respuesta": f"No pude obtener los datos del sistema: {e}"}
    if cliente:
        try:
            r = cliente.chat.completions.create(
                model=OPENAI_MODEL, temperature=0.3,
                messages=[{"role": "system", "content": SISTEMA_CHAT},
                          {"role": "user", "content": PLANTILLA_CHAT.format(
                              contexto=json.dumps(contexto, ensure_ascii=False, default=str), pregunta=p.pregunta)}])
            return {"respuesta": r.choices[0].message.content}
        except Exception as e:
            print(f"[ia] Error con OpenAI en el chat: {e}")
    return {"respuesta": chat_reglas(p.pregunta, contexto)}
