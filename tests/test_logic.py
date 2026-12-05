import pytest


@pytest.mark.parametrize("temp,esperado", [(5, False), (2, False), (8, False), (1.9, True), (8.1, True), (12, True)])
def test_fuera_de_rango(logic, temp, esperado):
    assert logic.fuera_de_rango(temp, 2, 8) is esperado


@pytest.mark.parametrize("temp,color", [(5, "verde"), (7.6, "amarillo"), (2.3, "amarillo"), (9, "rojo"), (1, "rojo")])
def test_semaforo(logic, temp, color):
    assert logic.estado_semaforo(temp, 2, 8) == color


def test_decidir_incidente(logic):
    assert logic.decidir_incidente(True, False) == "abrir"
    assert logic.decidir_incidente(False, True) == "cerrar"
    assert logic.decidir_incidente(True, True) is None
    assert logic.decidir_incidente(False, False) is None


def test_validar_lectura_ok(logic):
    l = logic.validar_lectura({"refrigeradora": "REF-01", "temperatura": "5.123", "humedad": 50})
    assert l == {"refrigeradora": "REF-01", "nombre": "REF-01", "temperatura": 5.12, "humedad": 50.0}


@pytest.mark.parametrize("data", [{}, {"refrigeradora": "R"}, {"refrigeradora": "R", "temperatura": "x"},
                                  {"refrigeradora": "R", "temperatura": 999}, "texto"])
def test_validar_lectura_invalida(logic, data):
    with pytest.raises(ValueError):
        logic.validar_lectura(data)
