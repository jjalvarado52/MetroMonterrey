from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union
import json

@dataclass
class TramoHorario:
    hora_inicio: time
    hora_fin: time
    frecuencia_segundos: float

    def contiene(self, hora:time)
        return hora >= hora_inicio and hora <= hora_fin

@dataclass
class Linea:
    id_linea: int
    color: str 
    frecuencia_segundos: float

class Estacion:
    def __init__(self, id_nodo: int, nombre: str, latitud: float, longitud: float, id_linea: int, tiene_ascensor: bool):
        self.id_nodo : int = id_nodo
        self.nombre : str = nombre
        self.latitud : float = latitud
        self.longitud : float = longitud
        self.id_linea : int = id_linea
        self.tiene_ascensor : bool = tiene_ascensor
        self.conexiones : list[Conexion] = []

    def __repr__(self) -> str:
        return f"Estacion({self.id_nodo}: {self.nombre} [{self.id_linea}])"

    def agregar_conexion(self, destino: 'Estacion', tiempo_segundos: float, es_transbordo: bool):
        self.conexiones.append(Conexion(destino, tiempo_segundos, es_transbordo))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Estacion):
            return False
        return self.id_nodo == other.id_nodo

    def __hash__(self) -> int:
        return hash(self.id_nodo)

@dataclass
class Conexion:
    estacion_destino: Estacion
    tiempo_segundos: float
    es_transbordo: bool

class RedMetro:
    def __init__(self, ruta_archivo: Union[str, Path]):
        # Clave id_nodo entero
        self.lineas: dict[int, Linea] = {}
        self.estaciones: dict[int, Estacion] = {}
        self.desde_json(ruta_archivo)

    # falta tiene_ascensor, frecuencias y ver como implementamos los transbordos
   def desde_json(self, ruta_archivo):
        with open(ruta_archivo) as f:
            datos = json.load(f)

        for linea in datos['lineas']:
            self.agregar_linea(Linea(linea['numero'], linea['color']))


        for i in range(len(datos['estaciones'])):
            datosEstacion = datos['estaciones'][i]
            estacion = Estacion(i, datosEstacion['nombre'], datosEstacion['latitud'], datosEstacion['longitud'], 
                                           datosEstacion['lineas'])
            self.agregar_estacion(estacion)


        # Añadir las conexiones
        for i in range(len(datos['estaciones'])):
            datosEstacion = datos['estaciones'][i]
            for conexion in datosEstacion['conexion']:
                self.estaciones[i].agregar_conexion(self.buscar_estacion(conexion))


    
    def agregar_linea(self, linea: Linea):
        self.lineas[linea.id_linea] = linea

    def agregar_estacion(self, estacion: Estacion):
        self.estaciones[estacion.id_nodo] = estacion

    # Ponemos Optional por si no existe una estacion para dicho id_nodo
    def obtener_estacion(self, id_nodo: int) -> Optional[Estacion]:
        return self.estaciones.get(id_nodo)

    def buscar_estacion(self, nombre: str) -> Optional[Estacion]:
        for estacion in self.estaciones.values():
            if estacion.nombre == nombre:
                return estacion