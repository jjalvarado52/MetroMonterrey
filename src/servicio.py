import json
from dataclasses import dataclass
from pathlib import Path

RUTA_DATOS = Path(__file__).parent / "datos.json" #genera la ruta al archivo de datos json que contiene la información de las estaciones y sus conexiones
print(RUTA_DATOS)
COLORES = {1: "#F2C200", 2: "#2E9E44", 3: "#D62828"}  # amarillo, verde, rojo

with open(RUTA_DATOS, encoding="utf-8") as f:
    _datos = json.load(f)

ESTACIONES = {e["nombre"]: e for e in _datos["estaciones"]}

@dataclass
class ResultadoRuta: #devuelve un objeto con la información de la ruta calculada, incluyendo las estaciones, el tiempo total y los transbordos
    estaciones: list[str]
    tiempo_total_min: float
    transbordos: list[str]

def nombres_estaciones() -> list[str]: # devuelve una lista de nombres de estaciones ordenadas alfabéticamente
    return sorted(ESTACIONES)