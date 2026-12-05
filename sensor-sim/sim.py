"""Simulador de sensores IoT de FríoSeguro.

Publica cada INTERVALO segundos la temperatura y humedad de varias refrigeradoras
en el tema MQTT  frioseguro/refrigeradoras/<id>.
Escucha  frioseguro/control/falla  para simular una falla (subida de temperatura) en la demo.
"""
import json
import os
import random
import time
from datetime import datetime, timezone

import paho.mqtt.client as mqtt

HOST = os.getenv("MQTT_HOST", "localhost")
PORT = int(os.getenv("MQTT_PORT", 1883))
INTERVALO = float(os.getenv("INTERVALO", 5))

REFRIGERADORAS = {
    "REF-01": "Vacunatorio – Refrigeradora 1",
    "REF-02": "Vacunatorio – Refrigeradora 2",
    "REF-03": "Farmacia – Refrigeradora 3",
    "REF-04": "Emergencia – Refrigeradora 4",
}
estado = {r: {"temp": random.uniform(4.0, 6.0), "falla": False} for r in REFRIGERADORAS}


def siguiente_temperatura(temp: float, falla: bool) -> float:
    """Paseo aleatorio que vuelve a ~5 °C; en falla sube hasta ~15 °C."""
    if falla:
        return min(temp + random.uniform(0.3, 0.7), 15.0)
    return temp + (5.0 - temp) * 0.15 + random.gauss(0, 0.12)


def on_connect(client, userdata, flags, reason_code, properties):
    print(f"[sim] Conectado a MQTT {HOST}:{PORT} ({reason_code})")
    client.subscribe("frioseguro/control/falla")


def on_message(client, userdata, msg):
    try:
        orden = json.loads(msg.payload)
        ref = orden["refrigeradora"]
        if ref in estado:
            estado[ref]["falla"] = bool(orden.get("activar", True))
            print(f"[sim] Falla {'ACTIVADA' if estado[ref]['falla'] else 'desactivada'} en {ref}")
    except Exception as e:
        print(f"[sim] Orden inválida: {e}")


def main():
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="frioseguro-sensores")
    c.on_connect, c.on_message = on_connect, on_message
    while True:
        try:
            c.connect(HOST, PORT)
            break
        except OSError:
            print("[sim] Esperando al broker MQTT...")
            time.sleep(2)
    c.loop_start()
    while True:
        for ref, nombre in REFRIGERADORAS.items():
            e = estado[ref]
            e["temp"] = siguiente_temperatura(e["temp"], e["falla"])
            lectura = {"refrigeradora": ref, "nombre": nombre, "temperatura": round(e["temp"], 2),
                       "humedad": round(random.uniform(45, 60), 1),
                       "ts": datetime.now(timezone.utc).isoformat()}
            c.publish(f"frioseguro/refrigeradoras/{ref}", json.dumps(lectura), qos=1)
        time.sleep(INTERVALO)


if __name__ == "__main__":
    main()
