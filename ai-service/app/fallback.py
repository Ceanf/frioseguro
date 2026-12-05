"""Diagnóstico por reglas: se usa en MODO DEMO (sin OPENAI_API_KEY) o si la API falla."""


def _riesgo(exceso: float, minutos: float) -> str:
    if exceso > 2 or minutos > 30:
        return "alto"
    if exceso >= 1:
        return "medio"
    return "bajo"


def diagnostico_reglas(lecturas: list[dict], temp_min: float, temp_max: float,
                       minutos_incidente: float | None = None) -> dict:
    temps = [float(l["temperatura"]) for l in lecturas] or [temp_max]
    ultima, maxima, minima = temps[-1], max(temps), min(temps)
    fuera = [t for t in temps if t < temp_min or t > temp_max]
    # duración real del incidente si la API la envía; si no, se estima (1 lectura cada 5 s)
    minutos = round(minutos_incidente) if minutos_incidente is not None else round(len(fuera) * 5 / 60)
    ventana = temps[-12:]  # ~1 minuto
    pendiente = (ventana[-1] - ventana[0]) if len(ventana) > 1 else 0

    if ultima < temp_min:
        causa = "Temperatura bajo el mínimo: posible termostato demasiado bajo, con riesgo de congelar las vacunas."
        acciones = ["Verificar y subir el termostato", "Revisar si hay vacunas congeladas (prueba de agitación)",
                    "Registrar el incidente en el formato de cadena de frío"]
        exceso = temp_min - minima
    elif pendiente >= 1.5:
        causa = "Subida brusca de temperatura: probablemente la puerta quedó abierta o mal cerrada."
        acciones = ["Cerrar la puerta y verificar el sello", "No abrir la refrigeradora hasta que se recupere",
                    "Registrar el incidente y el tiempo de exposición"]
        exceso = maxima - temp_max
    else:
        causa = "Subida gradual de temperatura: posible falla del compresor o corte de energía."
        acciones = ["Verificar la conexión eléctrica y el funcionamiento del equipo",
                    "Trasladar las vacunas a una refrigeradora o caja transportadora de respaldo",
                    "Avisar al responsable de cadena de frío de la red de salud"]
        exceso = maxima - temp_max

    riesgo = _riesgo(max(exceso, 0), minutos)
    return {"causa_probable": causa, "nivel_riesgo": riesgo, "minutos_fuera_de_rango": minutos,
            "temperatura_maxima": round(maxima, 2), "acciones": acciones,
            "resumen": f"Temperatura de {ultima:.1f} °C fuera del rango {temp_min:g}–{temp_max:g} °C. Riesgo {riesgo}.",
            "fuente": "reglas (modo demo)"}


def chat_reglas(pregunta: str, contexto: dict) -> str:
    refs = contexto.get("resumen", {}).get("refrigeradoras", [])
    if not refs:
        return "Aún no hay datos suficientes para responder."
    mas_inc = max(refs, key=lambda r: r["incidentes"])
    mas_caliente = max(refs, key=lambda r: r["temp_max"])
    lineas = [f"- {r['nombre']}: promedio {r['temp_promedio']} °C, máx {r['temp_max']} °C, "
              f"{r['incidentes']} incidente(s)" for r in refs]
    return ("(Modo demo, sin OpenAI) Resumen de las últimas 24 h:\n" + "\n".join(lineas) +
            f"\nMás incidentes: {mas_inc['nombre']}. Temperatura más alta: {mas_caliente['nombre']} "
            f"({mas_caliente['temp_max']} °C).")
