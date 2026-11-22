from dataclasses import dataclass
from datetime import time
from pathlib import Path
from typing import Optional, Union
import json
from collections import defaultdict

@dataclass
class TramoHorario:
    hora_inicio: time
    hora_fin: time
    frecuencia_segundos: float

@dataclass
class Linea:
    id_linea: int
    color: str 
    frecuencia_segundos: float
    frecuencias: list[dict]  # Lista de diccionarios con 'inicio', 'fin' y 'frecuencia'

class Estacion:
    def __init__(self, id_nodo: int, nombre: str, latitud: float, longitud: float, id_linea: int, nivel_de_accesibilidad: int):
        self.id_nodo : int = id_nodo
        self.nombre : str = nombre
        self.latitud : float = latitud
        self.longitud : float = longitud
        self.id_linea : int = id_linea
        self.nivel_de_accesibilidad : bool = nivel_de_accesibilidad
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
        # Necesario para la optimización del método y quizá nos es útil más adelante
        self.estaciones_por_nombre: dict[str, list[Estacion]] = defaultdict(list)
        self.desde_json(ruta_archivo)

    def set_hora_salida(self, hora_salida: str):
        self.hora_salida : str = hora_salida
        for linea in self.lineas.values():
                    frecuencias = linea.frecuencias
                    i_counter = 0
                    while (frecuencias[i_counter]['fin'] + ":00") < self.hora_salida and i_counter < len(frecuencias):  #selecciona el tramo horario que corresponde a la hora de salida, para obtener la frecuencia de paso del metro en ese tramo
                        i_counter += 1
                    linea.frecuencia_segundos = frecuencias[i_counter]['segundos']  #actualiza la frecuencia de paso del metro en la linea correspondiente a la hora de salida
        
    # falta tiene_ascensor
    def desde_json(self, ruta_archivo):
        with open(ruta_archivo, encoding="utf-8") as f:
            datos = json.load(f)
        for linea in datos['lineas']:
            self.agregar_linea(Linea(linea['numero'], linea['color'], None, linea['frecuencias']))  #la frecuencia se actualiza en set_hora_salida, por eso se pasa None

        id = 0
        for datosEstacion in datos['estaciones']:
            for linea in datosEstacion['lineas']:
                estacion = Estacion(id, datosEstacion['nombre'], datosEstacion['latitud'], datosEstacion['longitud'], 
                                           linea, datosEstacion['nivel_de_accesibilidad'])
                self.agregar_estacion(estacion)
                id += 1


        # Añadir las conexiones
        j = 0  # j tiene la posición en el json
        for i in range(len(self.estaciones)):
            linea = self.estaciones[i].id_linea
            datosEstacion = datos['estaciones'][j]
            conexiones = datosEstacion['conexion']
            for conexion in conexiones:
                estacion = self.buscar_estacion(conexion, linea)
                if estacion:
                    self.estaciones[i].agregar_conexion(estacion, 0, False)
            if len(datosEstacion['lineas']) > 1:
                for lin in datosEstacion['lineas']:
                    if lin != linea:
                        estacion = self.buscar_estacion(datosEstacion['nombre'], lin)
                        if estacion:
                            self.estaciones[i].agregar_conexion(estacion, 0, True)  #hay que añadir el tiempo de transbordo
            # Cuando llega a la ultima linea en la que pertenece, pasa a la siguiente estacion en el json
            if datosEstacion['lineas'][-1] == linea:  
                j += 1



    
    def agregar_linea(self, linea: Linea):
        self.lineas[linea.id_linea] = linea

    def agregar_estacion(self, estacion: Estacion):
        self.estaciones[estacion.id_nodo] = estacion
        self.estaciones_por_nombre[estacion.nombre].append(estacion) #Así conseguimos búsqueda por nombre en O(1)

    # Ponemos Optional por si no existe una estacion para dicho id_nodo
    def obtener_estacion(self, id_nodo: int) -> Optional[Estacion]:
        return self.estaciones.get(id_nodo)

    def buscar_estacion(self, nombre: str, linea: int) -> Optional[Estacion]:
        # Busca la estacion con el nombre y la linea dados
        estaciones = self.estaciones_por_nombre.get(nombre, [])
        for est_linea in estaciones:
            if est_linea.id_linea == linea:
                return est_linea
        return None