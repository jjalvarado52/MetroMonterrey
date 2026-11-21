from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union
import json
from datetime import time
from .costes import angulos_a_distancia, tiempo_tramo, tiempo_transbordo

def _a_hora(texto_sacado: str) -> time:
    """Queremos convertir un texto como 07:00 en un objeto de time, para luego operar mas comodamente"""
    """Hay un caso especial que tenemos que considerar, que es las 24:00 que sale en el json de datos, 
    pero datetime no lo procesa. Por lo tanto, lo capturamos y lo llamamos como time.max, osea hora maxima que es el final del dia"""
    if texto_sacado == "24:00":
        return time.max
    return time.fromisoformat(texto_sacado)

@dataclass
class TramoHorario:
    """Esta clase representa una franja/seccion del json, entre dos horas"""
    hora_inicio: time
    hora_fin: time
    frecuencia_segundos: float
    """Lo que nos interesa es la frenquencia en el intervalo, osea cada cuanto pasa el tren entre el rando de horas"""

    def contiene(self, hora:time) -> bool:
        """La funcion contiene la usamos para ver si la hora deseada case dentro de la franja"""
        return self.hora_inicio <= hora < self.hora_fin
    """Podemos ver que solo por uno de los dos lados tenemos puesto es =, esto es porque una hora
    no puede estar en dos franjas, por ejemplo las 10:00, por lo tanto la dejamos en la franja de encima siempre."""

@dataclass
class Linea:
    # Una linea guarda su numero y el otro su color
    # Luego tenemos dos listas de franjas, una para la hora punta y otra para la normal
    id_linea: int
    color: str 
    frecuencias: list[TramoHorario] = field(default_factory=list)
    frecuencias_punta: list[TramoHorario] = field(default_factory=list)

    # Dada una hora, nos da cada cuantos segundos pasa un tren
    # Priorizando primero la hora punta y luego las franjas horarias, si hay ambas gana la hora punta
    def intervalo_segundos(self, hora:time) -> float:
        for tramo in self.frecuencias_punta + self.frecuencias:
            if tramo.contiene(hora):
                return tramo.frecuencia_segundos
        raise ValueError(f"La linea {self.id_linea} no tiene servicio a las {hora.strftime('%H:%M')}")
        # Ponemos un error para las horas que no hay ninguno, asi se sabe porque no devuelve nada

    # El tiempo medio de espera lo calculamos como la mitad, esto es porque tu cuando llegas al anden
    # Pueden quedar 0 segundos o a veces 600, por lo tanto cogemos la media. 
    def espera_medio_segundos(self, hora: time) -> float:
        return self.intervalo_segundos(hora) / 2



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

    # falta tiene_ascensor, frecuencias 
    def desde_json(self, ruta_archivo):
        with open(ruta_archivo, encoding='utf-8') as f:
            datos = json.load(f)

        for linea in datos['lineas']:
            frecuencias = []
            for t in linea["frecuencias"]:
                frecuencias.append(TramoHorario(_a_hora(t['inicio']), _a_hora(t['fin']), t['segundos']))
            frecuencias_punta = []
            for t in linea.get("Frecuencias_punta", []):
                frecuencias_punta.append(TramoHorario(_a_hora(t['inicio']), _a_hora(t['fin']), t['segundos']))
            self.agregar_linea(Linea(linea["numero"], linea['color'], frecuencias, frecuencias_punta))
            # Para cada franja del JSON queremos crear un tramo horario, el resultado es una lista con la franja


        id = 0
        for datosEstacion in datos['estaciones']:
            for linea in datosEstacion['lineas']:
                estacion = Estacion(id, datosEstacion['nombre'], datosEstacion['latitud'], datosEstacion['longitud'], 
                                           linea, datosEstacion['tiene_ascensor'])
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
                        distancia = angulos_a_distancia(self.estaciones[i].latitud, self.estaciones[i].longitud,estacion.latitud, estacion.longitud)
                        self.estaciones[i].agregar_conexion(estacion, tiempo_tramo(distancia), False)
            if len(datosEstacion['lineas']) > 1:
                for lin in datosEstacion['lineas']:
                    if lin != linea:
                        estacion = self.buscar_estacion(datosEstacion['nombre'], lin)
                        if estacion:
                            self.estaciones[i].agregar_conexion(estacion, tiempo_transbordo, True)  #hay que añadir el tiempo de transbordo
            # Cuando llega a la ultima linea en la que pertenece, pasa a la siguiente estacion en el json
            if datosEstacion['lineas'][-1] == linea:  
                j += 1



    
    def agregar_linea(self, linea: Linea):
        self.lineas[linea.id_linea] = linea

    def agregar_estacion(self, estacion: Estacion):
        self.estaciones[estacion.id_nodo] = estacion

    # Ponemos Optional por si no existe una estacion para dicho id_nodo
    def obtener_estacion(self, id_nodo: int) -> Optional[Estacion]:
        return self.estaciones.get(id_nodo)

    def buscar_estacion(self, nombre: str, linea: int) -> Optional[Estacion]:
        # Busca la estacion con el nombre y la linea dados
        for estacion in self.estaciones_por_nombre.get(nombre, []):
            if estacion.id_linea == linea:
                return estacion
        return None

    def ids_estaciones(self, nombre: str) -> set[int]:
        ids = []
        for estacion in self.estaciones_por_nombre.get(nombre, []):
            ids.append(estacion.id_nodo)
        return ids
