def _lecturas(temps):
    return [{"ts": "2026-12-05T10:00:00+00:00", "temperatura": t} for t in temps]


def test_subida_brusca_es_puerta_abierta(fallback):
    d = fallback.diagnostico_reglas(_lecturas([5, 5.5, 6.5, 7.5, 8.5, 9.5]), 2, 8)
    assert "puerta" in d["causa_probable"].lower()
    assert len(d["acciones"]) <= 3


def test_subida_gradual_es_compresor(fallback):
    d = fallback.diagnostico_reglas(_lecturas([7.8, 7.9, 8.0, 8.1, 8.2, 8.3]), 2, 8)
    assert "compresor" in d["causa_probable"].lower()


def test_bajo_minimo(fallback):
    d = fallback.diagnostico_reglas(_lecturas([3, 2.5, 1.8]), 2, 8)
    assert "mínimo" in d["causa_probable"]


def test_riesgo(fallback):
    assert fallback.diagnostico_reglas(_lecturas([8, 11.5]), 2, 8)["nivel_riesgo"] == "alto"
    assert fallback.diagnostico_reglas(_lecturas([8, 8.3]), 2, 8)["nivel_riesgo"] == "bajo"


def test_chat_reglas(fallback):
    ctx = {"resumen": {"refrigeradoras": [
        {"nombre": "A", "temp_promedio": 5, "temp_max": 6, "incidentes": 0},
        {"nombre": "B", "temp_promedio": 6, "temp_max": 12, "incidentes": 2}]}}
    r = fallback.chat_reglas("¿cuál falló más?", ctx)
    assert "Más incidentes: B" in r


def test_riesgo_alto_por_duracion(fallback):
    # desviación pequeña pero el incidente ya lleva más de 30 minutos
    d = fallback.diagnostico_reglas(_lecturas([8.2, 8.3]), 2, 8, minutos_incidente=35)
    assert d["nivel_riesgo"] == "alto"
    assert d["minutos_fuera_de_rango"] == 35
