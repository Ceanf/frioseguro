"""Reglas de negocio de la cadena de frío (sin dependencias externas, fáciles de probar)."""

MARGEN_ALERTA = 0.5  # °C antes del límite en que el semáforo pasa a amarillo


def fuera_de_rango(temp: float, tmin: float, tmax: float) -> bool:
    """True si la temperatura está fuera del rango seguro."""
    return temp < tmin or temp > tmax


def estado_semaforo(temp: float, tmin: float, tmax: float, margen: float = MARGEN_ALERTA) -> str:
    """Devuelve 'rojo', 'amarillo' o 'verde' según qué tan cerca está de los límites."""
    if fuera_de_rango(temp, tmin, tmax):
        return "rojo"
    if temp <= tmin + margen or temp >= tmax - margen:
        return "amarillo"
    return "verde"


def decidir_incidente(fuera: bool, hay_incidente_abierto: bool):
    """Decide qué hacer con el incidente de una refrigeradora.

    - 'abrir'  -> la lectura salió de rango y no había incidente abierto
    - 'cerrar' -> la lectura volvió al rango y había un incidente abierto
    - None     -> no hay cambio
    """
    if fuera and not hay_incidente_abierto:
        return "abrir"
    if not fuera and hay_incidente_abierto:
        return "cerrar"
    return None


def validar_lectura(data: dict) -> dict:
    """Valida y normaliza el JSON que llega por MQTT. Lanza ValueError si es inválido."""
    if not isinstance(data, dict):
        raise ValueError("La lectura debe ser un objeto JSON")
    ref = str(data.get("refrigeradora", "")).strip()
    if not ref:
        raise ValueError("Falta el campo 'refrigeradora'")
    try:
        temp = float(data["temperatura"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("Temperatura inválida")
    if not -40 <= temp <= 60:
        raise ValueError("Temperatura fuera de los límites físicos del sensor")
    hum = data.get("humedad")
    hum = float(hum) if hum is not None else None
    return {
        "refrigeradora": ref,
        "nombre": str(data.get("nombre") or ref),
        "temperatura": round(temp, 2),
        "humedad": round(hum, 1) if hum is not None else None,
    }
