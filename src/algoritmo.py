from dataclasses import dataclass, field
from typing import Optional
import heapq

from .modelos import RedMetro, Estacion, distancia_km, minutos_a_hora, VELOCIDAD_MAXIMA_KMH


@dataclass
class Ruta:
    """Resultado de una búsqueda, con todo lo que necesita la interfaz."""
    estaciones: list[Estacion]                              # nodos recorridos en orden (incluye los dos nodos de cada transbordo)
    tiempo_total_seg: float                                 # g(destino): espera inicial + viaje + transbordos
    hora_salida_min: int
    transbordos: list[str] = field(default_factory=list)    # nombres de las estaciones donde se cambia de línea
    nodos_expandidos: int = 0                               # útil para la memoria (eficiencia del A*)
    tiempos: list[float] = field(default_factory=list)      # g de cada estación de la ruta (segundos desde la hora de salida)

    @property
    def tiempo_total_min(self) -> float:
        return self.tiempo_total_seg / 60

    @property
    def hora_llegada(self) -> str:
        return minutos_a_hora(self.hora_salida_min + self.tiempo_total_min)

    @property
    def nombres(self) -> list[str]:
        """Nombres de las estaciones sin repetir la de transbordo."""
        res: list[str] = []
        for e in self.estaciones:
            if not res or res[-1] != e.nombre:
                res.append(e.nombre)
        return res


class Buscador_A_estrella:
    def __init__(self, red_metro: RedMetro):
        self.red_metro = red_metro

    def espera_media(self, id_linea: int, minuto: float) -> Optional[float]:
        """Espera media en el andén = la mitad de la frecuencia de paso. None si la línea no tiene servicio."""
        frecuencia = self.red_metro.lineas[id_linea].frecuencia_segundos(int(minuto))
        return None if frecuencia is None else frecuencia / 2

    def buscar(self, nombre_origen: str, nombre_destino: str, hora_salida_min: int,
               nivel_accesibilidad: int = 0) -> Optional[Ruta]:
        """A* desde una estación a otra (por nombre). Las estaciones de transbordo tienen un nodo por línea,
        así que todos los nodos del origen son posibles inicios y todos los del destino son metas."""
        accesible = lambda e: e.nivel_de_accesibilidad >= nivel_accesibilidad
        origenes = [e for e in self.red_metro.estaciones_por_nombre[nombre_origen] if accesible(e)]
        destinos = {e.id_nodo for e in self.red_metro.estaciones_por_nombre[nombre_destino] if accesible(e)}
        if not origenes or not destinos:
            return None
        self.destinos = [self.red_metro.obtener_estacion(i) for i in destinos]

        # Lista abierta: cola de prioridad por f(n) = g(n) + h(n). Lista cerrada: conjunto (pertenencia en O(1)).
        abierta: list[tuple[float, int]] = []
        g_actual: dict[int, float] = {}       # g(n): mejor coste (segundos) conocido hasta cada nodo
        precedido_por: dict[int, int] = {}    # para reconstruir el camino
        cerrada: set[int] = set()

        # g(origen) = espera media al primer tren de esa línea
        for e in origenes:
            espera = self.espera_media(e.id_linea, hora_salida_min)
            if espera is None:
                continue  # esa línea no tiene servicio a esa hora
            g_actual[e.id_nodo] = espera
            heapq.heappush(abierta, (espera + self.heuristica(e), e.id_nodo))

        expandidos = 0
        while abierta:
            f_n, id_actual = heapq.heappop(abierta)
            if id_actual in cerrada:
                continue  # borrado perezoso: era una entrada antigua con peor f(n)
            if id_actual in destinos:
                ruta = self.reconstruir_ruta(id_actual, precedido_por)
                transbordos = [ruta[i].nombre for i in range(1, len(ruta)) if ruta[i].nombre == ruta[i - 1].nombre]
                tiempos = [g_actual[e.id_nodo] for e in ruta]
                return Ruta(ruta, g_actual[id_actual], hora_salida_min, transbordos, expandidos, tiempos)
            cerrada.add(id_actual)
            expandidos += 1
            estacion = self.red_metro.obtener_estacion(id_actual)

            for conexion in estacion.conexiones:
                vecino = conexion.estacion_destino
                if vecino.id_nodo in cerrada or not accesible(vecino):
                    continue
                coste = conexion.tiempo_segundos
                if conexion.es_transbordo:
                    # andar entre andenes + esperar al tren de la nueva línea (a la hora a la que llegamos)
                    espera = self.espera_media(vecino.id_linea, hora_salida_min + g_actual[id_actual] / 60)
                    if espera is None:
                        continue
                    coste += espera
                g_tentativa = g_actual[id_actual] + coste
                if vecino.id_nodo not in g_actual or g_tentativa < g_actual[vecino.id_nodo]:
                    g_actual[vecino.id_nodo] = g_tentativa
                    precedido_por[vecino.id_nodo] = id_actual
                    heapq.heappush(abierta, (g_tentativa + self.heuristica(vecino), vecino.id_nodo))
        return None  # no hay camino que cumpla las condiciones

    def reconstruir_ruta(self, id_destino: int, precedido_por: dict[int, int]) -> list[Estacion]:
        ruta: list[Estacion] = []
        id_actual: Optional[int] = id_destino
        while id_actual is not None:  # los nodos de origen no tienen predecesor
            ruta.append(self.red_metro.obtener_estacion(id_actual))
            id_actual = precedido_por.get(id_actual)
        ruta.reverse()
        return ruta

    def heuristica(self, estacion: Estacion) -> float:
        """h(n): segundos que tardaría el tren en línea recta hasta el destino más cercano yendo siempre
        a velocidad máxima. Nunca sobreestima el coste real (admisible) y es consistente."""
        km = min(distancia_km(estacion.latitud, estacion.longitud, d.latitud, d.longitud) for d in self.destinos)
        return km / VELOCIDAD_MAXIMA_KMH * 3600
