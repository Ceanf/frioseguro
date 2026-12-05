import pytest

pytest.importorskip("paho.mqtt.client")


def test_temperatura_normal_se_mantiene_en_rango(sim):
    t = 5.0
    for _ in range(500):
        t = sim.siguiente_temperatura(t, falla=False)
        assert 2 < t < 8


def test_falla_sube_temperatura(sim):
    t = 5.0
    for _ in range(20):
        t = sim.siguiente_temperatura(t, falla=True)
    assert t > 8
