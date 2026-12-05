"""Carga los módulos de lógica pura de cada servicio sin instalar sus dependencias."""
import importlib.util
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]


def cargar(ruta_relativa: str, nombre: str):
    spec = importlib.util.spec_from_file_location(nombre, RAIZ / ruta_relativa)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture(scope="session")
def logic():
    return cargar("api/app/logic.py", "logic")


@pytest.fixture(scope="session")
def fallback():
    return cargar("ai-service/app/fallback.py", "fallback")


@pytest.fixture(scope="session")
def sim():
    return cargar("sensor-sim/sim.py", "sim")
