import os
import time
from datetime import datetime, timezone

from sqlalchemy import (JSON, Column, DateTime, Float, Integer, String,
                        create_engine)
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./frioseguro.db")

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
Base = declarative_base()


def ahora():
    return datetime.now(timezone.utc)


class Lectura(Base):
    __tablename__ = "lecturas"
    id = Column(Integer, primary_key=True)
    refrigeradora = Column(String(20), index=True, nullable=False)
    nombre = Column(String(80))
    temperatura = Column(Float, nullable=False)
    humedad = Column(Float)
    ts = Column(DateTime(timezone=True), default=ahora, index=True)


class Incidente(Base):
    __tablename__ = "incidentes"
    id = Column(Integer, primary_key=True)
    refrigeradora = Column(String(20), index=True, nullable=False)
    nombre = Column(String(80))
    inicio = Column(DateTime(timezone=True), default=ahora)
    fin = Column(DateTime(timezone=True), nullable=True)
    temp_max = Column(Float)
    temp_min = Column(Float)
    estado = Column(String(10), default="abierto")  # abierto | cerrado
    diagnostico = Column(JSON, nullable=True)


def init_db(reintentos: int = 30):
    """Crea las tablas; espera a que PostgreSQL esté listo."""
    for i in range(reintentos):
        try:
            Base.metadata.create_all(engine)
            return
        except Exception as e:  # la BD aún no acepta conexiones
            print(f"[api] Esperando base de datos ({i + 1}/{reintentos}): {e.__class__.__name__}")
            time.sleep(2)
    raise RuntimeError("No se pudo conectar a la base de datos")
