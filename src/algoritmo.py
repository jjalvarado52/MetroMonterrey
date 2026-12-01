from typing import Optional
from modelos import RedMetro, Conexion, Estacion, tiempo_minimo, distancia_km, minutos_a_hora, _a_hora, time_a_segundos
from dataclasses import dataclass, field
import heapq
from datetime import time
from trenes import SimulacionTrenes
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
    def __init__(self, red_metro: RedMetro, simulacion: SimulacionTrenes):
        self.red_metro = red_metro
        self.simulacion = simulacion

    def algoritmo(self, ids_origen: set[int], ids_destino: set[int], hora: time, nivel_accesibilidad) -> tuple[list[Estacion], list[str], float, list[float], int]:
        # Implementación del algoritmo A* para encontrar la ruta óptima en el grafo
        # Retorna: estaciones de la ruta, nombres de los transbordos, coste total g(meta),
        # la g de cada estación de la ruta y el número de nodos expandidos.
        
        # Declaramos la lista abierta que será una lista por prioridad (heapq) y 
        # la cerrada que será un conjunto (nos interesa estudiar la pertenencia)
        abierta: list[tuple[float, int]] = [] # La clave es la función f(n) (coste total estimado)
        g_actual: dict[int, float] = {} # Aquí guardamos el coste acumulado para cada nodo conocido g(n)
        precedido_por: dict[int,int] = {} # Guardamos qué nodo precede al actual en la ruta más corta encontrada
        cerrada: set[int] = set()
        nodos_expandidos = 0 # Cuántos nodos sacamos de la abierta y expandimos (para medir la eficiencia en la memoria)
        # Como la meta puede ser un conjunto de nodos ya que hay estaciones con dos lineas, solo queremos un nodo de destino
        # Por lo tanto, como un set no se puede indexar lo convertimos en algo que se puede recorrer y con next cogemos el primero
        id_meta = next(iter(ids_destino))
        for id_origen in ids_origen:
            # Recorre todos los nodos de la estacion de origen. Dependiendo si es normal o de transbordo tienen numeros diferentes
            g_actual[id_origen] = 0.0
            # Metemos el nodo en la lista con su prioridad f = g + h, nos permite ordenar A* el algoritmo
            heapq.heappush(abierta, (g_actual[id_origen] + self.heuristica(id_origen, id_meta), id_origen))

        while abierta: # Mientras la lista abierta no esté vacía
            # Sacamos el nodo con menor f(n) de la lista abierta
            f_n, id_actual = heapq.heappop(abierta)
            if id_actual in cerrada: continue # Borrado perezoso mencionado abajo
            if id_actual in ids_destino:
                # Hemos llegado al destino, reconstruimos la ruta y la devolvemos
                est_ruta, transbordos = self.reconstruir_ruta(id_actual, precedido_por)
                tiempos = [g_actual[est.id_nodo] for est in est_ruta] # g de cada estación de la ruta (la usa la interfaz para las horas)
                return est_ruta, transbordos, g_actual[id_actual], tiempos, nodos_expandidos
            cerrada.add(id_actual)
            nodos_expandidos += 1
            estacion = self.red_metro.obtener_estacion(id_actual)
            if estacion is None:
                raise ValueError(f"No se encontró la estación con id_nodo {id_actual}") # Hemos llegado a un id_nodo que no corresponde a ninguna estación, error
            conexiones = estacion.conexiones
            for conexion in conexiones:
                id_vecino = conexion.estacion_destino.id_nodo
                vecino : Optional[Estacion] = self.red_metro.obtener_estacion(id_vecino)
                if vecino is None: raise ValueError(F"el método algoritmo ha intentado explorar la estación {id_vecino} por id que no existe")
                if id_vecino in cerrada or (conexion.es_transbordo and (
                    nivel_accesibilidad > estacion.nivel_accesibilidad or nivel_accesibilidad > vecino.nivel_accesibilidad)):
                    # Saltamos el nodo ya visitado o el trasbordo no accesible (ya sea pq el anden en el que estamos o al que iríamos no lo sea)
                    continue
                # Llamamos a coste conexión con la hora a la que lleguemos a la estación actual, que es la que nos interesa para calcular la espera,
                # no la hora de salida
                # Calculamos la g tentativa del vecino actual
                coste = self.coste_conexion(conexion, time_a_segundos(hora) + g_actual[id_actual], estacion, precedido_por)
                # Si el coste es -1 ya no pasan más trenes en este andén, saltamos el nodo correspondiente
                if coste == -1: continue
                g_tentativa = g_actual[id_actual] + coste
                # Si no conocíamos ningún camino al nodo vecino (no hemos registrado su peso en g) o este camino es mejor
                if id_vecino not in g_actual or g_tentativa < g_actual[id_vecino]: #
                    # Añadimos el nodo vecino a la lista abierta con su nuevo f(n) y registramos/actualizamos el valor de g.
                    # Si ya conocíamos un camino hasta este nodo y por tanto ya había un par en la lista abieta que lo tenía como valor,
                    # no es eficiente borrarlo ahora (tendríamos que recorrer la lista linealmente), por lo que aplicamos borrado perezoso
                    # dado que el algoritmo nos garantiza que saldrá antes de la lista abierta el que tiene menor f(n), por tanto se omitirá
                    # eficientemente al hacer la comprobación "if id_vecino in cerrada"
                    heapq.heappush(abierta, (g_tentativa + self.heuristica(id_vecino, id_meta), id_vecino))
                    g_actual[id_vecino] = g_tentativa
                    precedido_por[id_vecino] = id_actual # En la mejor ruta encontrada hasta ahora hasta id_vecino, le precede id_actual
        return [], [], -1, [], nodos_expandidos # Si la lista abierta está vacía y no hemos alcanzado el destino, no existe un camino entre origen y destino       

    def reconstruir_ruta(self, id_destino: int, precedido_por: dict[int,int]) -> tuple[list[Estacion], list[str]]:
        ruta : list[Estacion] = []
        transbordos : list[str] = []
        id_actual = id_destino
        est_ult_nombre = None
        while id_actual is not None: # Más eficiente que ver si está en precedido_por
            est = self.red_metro.obtener_estacion(id_actual)
            if est is None: raise ValueError(F"No existe la estacion con id {id_actual}")
            # Si el nombre de la estación anterior y la actual es el mismo, se trata de un transbordo
            if((est_ult_nombre is not None) and est_ult_nombre == est.nombre): transbordos.append(est_ult_nombre)
            est_ult_nombre = est.nombre
            ruta.append(est)
            id_actual = precedido_por.get(id_actual) # Vamos al predecesor (el origen no tiene, devuelve None y se acaba el bucle)     
        ruta.reverse()
        transbordos.reverse()
        return ruta, transbordos

    # Vamos a definir la g(n)
    # Esta funcion nos deja ver cuando cuesta recorrer una arista, nos ayuda para ver cuanto sumar a g
    def coste_conexion(self, conexion: Conexion, hora: float, estacion_actual: Estacion, precedido_por : dict[int,int]) -> float:
        # Si se trata de un transbordo no hay que esperar al tren si no que devolvemos el tiempo que nos tenemos que desplazar al andén
        if conexion.es_transbordo: return conexion.tiempo_segundos
        espera = 0
        id_anterior = precedido_por.get(estacion_actual.id_nodo)
        # Si la anterior conexión fue transbordo o estamos empezando el viaje debemos añadir el tiempo de espera
        if id_anterior is None or estacion_actual.id_linea != self.red_metro.estaciones[id_anterior].id_linea: 
            espera = self.simulacion.tiempo_espera(conexion, hora)
            # Si ya no pasan más trenes espera es -1, devolvemos este valor
            if espera == -1: return -1
            self.esperar_vehiculo = False
        # Como no hay trasbordo, es simplemente un tramo
        return conexion.tiempo_segundos + espera

    #Calculamos la distancia hasta la meta con la funcion que lleva de angulo a distancia y de distancia a tiempo
    # Miramos la manera mas rapida de llegar, osea con la velocidad maxima del metro
    def heuristica(self, id_estacion: int, ids_destino: int) -> float:
        e = self.red_metro.estaciones[id_estacion]
        meta = self.red_metro.estaciones[ids_destino]
        return tiempo_minimo(distancia_km(e.latitud, e.longitud, meta.latitud, meta.longitud))
    
    # El usuario puede elegir las estacion por nombre
    def rutaOptima(self, nombre_origen : str, nombre_destino : str, hora : int, nivel_accesibilidad : int) -> Ruta:
        # Aqui transformamos los nombres de las estaciones pedidas en nodos, que es con lo que trabaja el grafo
        estacion_origen_ids = self.red_metro.ids_estaciones(nombre_origen)
        estacion_destino_ids = self.red_metro.ids_estaciones(nombre_destino)
        # Si alguna de las estaciones pedidas no existe lanza un error
        if not estacion_origen_ids:
            raise ValueError(F"No existe la estacion de origen introducida {nombre_origen}")
        if not estacion_destino_ids:
            raise ValueError(F"No existe la estacion de destino introducida {nombre_destino}")
        # Filtramos los nodos en origen y destino que cumplen con el nivel de accesibilidad
        estacion_origen_ids = {
            i for i in estacion_origen_ids
            if self.red_metro.estaciones[i].nivel_accesibilidad >= nivel_accesibilidad
        }
        estacion_destino_ids = {
            i for i in estacion_destino_ids
            if self.red_metro.estaciones[i].nivel_accesibilidad >= nivel_accesibilidad
        }
        if not estacion_origen_ids:
            raise ValueError(f"La estación de origen {nombre_origen} no cumple con el nivel de accesibilidad requerido")
        if not estacion_destino_ids:
            raise ValueError(f"La estación de destino {nombre_destino} no cumple con el nivel de accesibilidad requerido")
        # Si son la misma devolvemos la ruta con un único nodo con tiempo 0
        if nombre_origen == nombre_destino:
            repr_origen = self.red_metro.estaciones[next(iter(estacion_origen_ids))]
            return Ruta([repr_origen], 0.0, hora)
        # Si no existe la ruta, tiempo est -1
        lista_est, transbordos, tiempo_ruta, tiempos, nodos_expandidos = self.algoritmo(estacion_origen_ids, estacion_destino_ids, _a_hora(minutos_a_hora(hora)), nivel_accesibilidad)
        return Ruta(lista_est, tiempo_ruta, hora, transbordos, nodos_expandidos, tiempos)
        
