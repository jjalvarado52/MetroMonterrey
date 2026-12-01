from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union
import json
import math
from datetime import time
from collections import defaultdict
# TODO: revisar esta solución para q no de import circular
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from trenes import Recorrido

# --- Parámetros del modelo de tiempos (supuestos, hay que justificarlos/referenciarlos en la memoria) ---
VELOCIDAD_MEDIA_KMH = 35.0      # velocidad media del tren entre dos estaciones (acelera, va y frena)
VELOCIDAD_MAXIMA_KMH = 80.0     # velocidad máxima del tren, se usa en la heurística (h nunca sobreestima)
TIEMPO_PARADA_SEG = 20.0        # tiempo que el tren está parado en cada estación
TIEMPO_TRANSBORDO_SEG = 180.0   # tiempo andando entre andenes al hacer transbordo
APERTURA_MIN = 5 * 60           # el metro abre a las 05:00 ...
CIERRE_MIN = 24 * 60            # ... y cierra a las 24:00
VELOCIDAD_MEDIA_BUS_KMH = 30.0   # velocidad media de un bus, se usa en la heurística (h nunca sobreestima)
VELOCIDAD_MAXIMA_BUS_KMH = 50.0  # velocidad máxima de un bus, se usa en la heurística (h nunca sobreestima)


def distancia_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distancia en km entre dos puntos de la Tierra (fórmula del haversine)."""
    radio_tierra = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * radio_tierra * math.asin(math.sqrt(a))


def hora_a_minutos(hora: str) -> int:
    """Convierte 'HH:MM' en minutos desde las 00:00. Lanza ValueError si el formato o la hora no son válidos."""
    partes = hora.strip().split(":")
    if len(partes) != 2 or not partes[0].isdigit() or not partes[1].isdigit():
        raise ValueError(f"Formato de hora no válido: '{hora}' (usa HH:MM)")
    h, m = int(partes[0]), int(partes[1])
    if h == 24 and m == 0:  # '24:00' aparece en el JSON como fin del último tramo
        return CIERRE_MIN
    if not (0 <= h <= 23 and 0 <= m <= 59):
        raise ValueError(f"Hora no válida: '{hora}'")
    return h * 60 + m


def minutos_a_hora(minutos: float) -> str:
    minutos = int(round(minutos)) % (24 * 60)
    return f"{minutos // 60:02d}:{minutos % 60:02d}"

def tiempo_minimo(distancia: float) -> float:
    # distancia_media viene en km (de distancia_km) y la velocidad en km/h -> pasamos a metros y m/s para que salgan segundos
    return distancia * 1000 / (VELOCIDAD_MAXIMA_KMH/3.6)

def time_a_segundos(hora: time):
    return hora.hour * 3600 + hora.minute * 60 + hora.second

def _a_hora(texto_sacado: str) -> time:
    """Queremos convertir un texto como 07:00 en un objeto de time, para luego operar mas comodamente"""
    """Hay un caso especial que tenemos que considerar, que es las 24:00 que sale en el json de datos, 
    pero datetime no lo procesa. Por lo tanto, lo capturamos y lo llamamos como time.max, osea hora maxima que es el final del dia"""
    if texto_sacado == "24:00":
        return time.max
    return time.fromisoformat(texto_sacado)


def en_servicio(minutos: int) -> bool:
    return APERTURA_MIN <= minutos < CIERRE_MIN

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
    id_linea: int
    color: str
    tipo: str = "metro"  # metro o bus
    frecuencias: list[TramoHorario] = field(default_factory=list) # tramos {'inicio', 'fin', 'segundos'}
    frecuencias_punta: list[TramoHorario] = field(default_factory=list) # tramos de hora punta, tienen prioridad sobre los normales

    @property
    def es_bus(self) -> bool:
        return self.tipo == "bus"
    
    # Dada una hora, nos da cada cuantos segundos pasa un tren
    # Priorizando primero la hora punta y luego las franjas horarias, si hay ambas gana la hora punta
    def intervalo_segundos(self, hora:time) -> float:
        for tramo in self.frecuencias_punta + self.frecuencias:
            if tramo.contiene(hora):
                return tramo.frecuencia_segundos
        raise ValueError(f"La linea {self.id_linea} no tiene servicio a las {hora.strftime('%H:%M')}")
        # Ponemos un error para las horas que no hay ninguno, asi se sabe porque no devuelve nada
    
    # TODO: probablemente borrar esto
    # El tiempo medio de espera lo calculamos como la mitad, esto es porque tu cuando llegas al anden
    # Pueden quedar 0 segundos o a veces 600, por lo tanto cogemos la media. 
    def espera_medio_segundos(self, hora: time) -> float:
        return self.intervalo_segundos(hora) / 2
    


class Estacion:
    def __init__(self, id_nodo: int, nombre: str, latitud: float, longitud: float, id_linea: int, nivel_accesibilidad: int):
        self.id_nodo: int = id_nodo
        self.nombre: str = nombre
        self.latitud: float = latitud
        self.longitud: float = longitud
        self.id_linea: int = id_linea
        self.nivel_accesibilidad: int = nivel_accesibilidad  # 0, 1 o 2 según el JSON
        self.conexiones: list[Conexion] = []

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
    tiempo_segundos: float   # tiempo de viaje en tren, o tiempo andando si es transbordo (la espera se suma en el A*)
    es_transbordo: bool
    recorrido: Optional['Recorrido'] = None
    indice_parada: int = -1


class RedMetro:
    """Grafo del metro. Se carga una vez y no se modifica (se puede compartir entre usuarios)."""

    def __init__(self, ruta_archivo: Union[str, Path]):
        # Clave id_nodo entero
        self.lineas: dict[int, Linea] = {}
        self.estaciones: dict[int, Estacion] = {}
        # Una estación de transbordo tiene un nodo por cada línea; aquí los agrupamos por nombre
        self.estaciones_por_nombre: dict[str, list[Estacion]] = defaultdict(list)
        self.desde_json(ruta_archivo)

    # Se introducen los datos de datos.json
    def desde_json(self, ruta_archivo):
        with open(ruta_archivo, encoding="utf-8") as f:
            datos = json.load(f)

        # Datos de las líneas
        for linea in datos['lineas']:
            frecuencias = []
            for t in linea["frecuencias"]:
                frecuencias.append(TramoHorario(_a_hora(t['inicio']), _a_hora(t['fin']), t['segundos']))
            frecuencias_punta = []
            for t in linea.get("frecuencias_hora_punta", []):
                frecuencias_punta.append(TramoHorario(_a_hora(t['inicio']), _a_hora(t['fin']), t['segundos']))
            self.agregar_linea(Linea(linea["numero"], linea['color'], linea.get("tipo", "metro"), frecuencias, frecuencias_punta))
            # Para cada franja del JSON queremos crear un tramo horario, el resultado es una lista con la franja        

        # Datos de las estaciones
        # Un nodo por cada (estación, línea)
        id = 0
        for datos_estacion in datos['estaciones']:
            # Hay un nodo por cada línea a la que pertenece la estación
            for linea in datos_estacion['lineas']:
                # Todas las líneas de Bus tienen nivel 2 de accesibilidad
                acc = 2 if self.lineas[linea].es_bus else datos_estacion['nivel_de_accesibilidad']
                self.agregar_estacion(Estacion(id, datos_estacion['nombre'], datos_estacion['latitud'],
                                               datos_estacion['longitud'], linea, acc))
                id += 1

        # Conexiones: tramos de tren dentro de la misma línea y transbordos dentro de la misma estación
        for datos_estacion in datos['estaciones']:
            for linea in datos_estacion['lineas']: # Por cada línea que tiene la estación
                origen = self.buscar_estacion(datos_estacion['nombre'], linea) # origen tiene el nodo de la estación
                if origen is None: raise ValueError(F"Se intentó agregar una conexión a la estación {datos_estacion['nombre']} que no existe en la carga del json")
                for vecina_tiempo in datos_estacion['conexion']:
                    # Si la conexión especifica línea, la ignoramos para las demás líneas
                    if 'linea' in vecina_tiempo and vecina_tiempo['linea'] != linea:
                        continue
                    vecina = self.buscar_estacion(vecina_tiempo['estacion'], linea)
                    if vecina:
                        origen.agregar_conexion(vecina, vecina_tiempo['tiempo']*60, False)
                # Transbordos:
                for otra_linea in datos_estacion['lineas']:
                    if otra_linea != linea:
                        otra = self.buscar_estacion(datos_estacion['nombre'], otra_linea)
                        if otra is None: raise ValueError(F"Se intentó agregar un transbordo a la estación {datos_estacion['nombre']} que no existe en la carga del json")
                        origen.agregar_conexion(otra, TIEMPO_TRANSBORDO_SEG, True)

    """Como los tiempos entre estaciones se declaran en el json y se almacenan en los objetos conexión, buscamos
    el objeto correspondiente de dicho tipo, puede ser un método estático ya que no utiliza los datos de la
    instancia que hemos creado (valdría para otras redes si se ampliara la aplicación, etc)"""
    @staticmethod
    def tiempo_tramo(a: Estacion, b: Estacion) -> float:
        for conexion in a.conexiones:
            if conexion.estacion_destino == b: return conexion.tiempo_segundos
        # Devolvemos -1 si no existe conexión entre ambas estaciones
        return -1
        """ IMPLE ANTERIOR BASADA EN DISTANCIAS
        Segundos de viaje entre dos estaciones seguidas: distancia / velocidad media + parada.
        km = distancia_km(a.latitud, a.longitud, b.latitud, b.longitud)
        velocidad = VELOCIDAD_MEDIA_BUS_KMH if self.lineas[a.id_linea].es_bus else VELOCIDAD_MEDIA_KMH
        return km / velocidad * 3600 + TIEMPO_PARADA_SEG """

    def agregar_linea(self, linea: Linea):
        self.lineas[linea.id_linea] = linea

    def agregar_estacion(self, estacion: Estacion):
        self.estaciones[estacion.id_nodo] = estacion
        self.estaciones_por_nombre[estacion.nombre].append(estacion)  # búsqueda por nombre en O(1)

    def nombres_estaciones(self) -> list[str]:
        """Nombres sin repetir (las de transbordo salen una sola vez), en el orden del JSON."""
        return list(self.estaciones_por_nombre.keys())

    def lineas_de(self, nombre: str) -> list[int]:
        return [e.id_linea for e in self.estaciones_por_nombre.get(nombre, [])]

    # Ponemos Optional por si no existe una estacion para dicho id_nodo
    def obtener_estacion(self, id_nodo: Optional[int]) -> Optional[Estacion]:
        if id_nodo is None: return None
        return self.estaciones.get(id_nodo)

    def buscar_estacion(self, nombre: str, linea: int) -> Optional[Estacion]:
        # Busca la estacion con el nombre y la linea dados
        for est_linea in self.estaciones_por_nombre.get(nombre, []):
            if est_linea.id_linea == linea:
                return est_linea
        return None

    def ids_estaciones(self, nombre: str) -> set[int]:
            ids = set()
            for estacion in self.estaciones_por_nombre.get(nombre, []):
                ids.add(estacion.id_nodo)
            return ids
