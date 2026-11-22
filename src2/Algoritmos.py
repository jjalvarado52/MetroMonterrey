from typing import Optional
from .modelos import RedMetro, Conexion
import heapq
from datetime import time
from .costes import angulos_a_distancia, tiempo_minimo

class Buscador_A_estrella:
    def __init__(self, red_metro: RedMetro):
        self.red_metro = red_metro

    def algoritmo(self, ids_origen: set[int], ids_destino: set[int], hora: time, nivel_accesibilidad) -> Optional[list[int]]:
        # Implementación del algoritmo A* para encontrar la ruta óptima en el grafo
        # Retorna una lista de id_nodo que representa la ruta encontrada.
        
        # Declaramos la lista abierta que será una lista por prioridad (heapq) y 
        # la cerrada que será un conjunto (nos interesa estudiar la pertenencia)
        abierta: list[tuple[float, int]] = [] # La clave es la función f(n) (coste total estimado)
        g_actual: dict[int, float] = {} # Aquí guardamos el coste acumulado para cada nodo conocido g(n)
        precedido_por: dict[int,int] = {} # Guardamos qué nodo precede al actual en la ruta más corta encontrada
        cerrada: set[int] = set()
        # Como la meta puede ser un conjunto de nodos ya que hay estaciones con dos lineas, solo queremos un nodo de destino
        # Por lo tanto, como un set no se puede indexar lo convertimos en algo que se puede recorrer y con next cogemos el primero
        id_meta = next(iter(ids_destino))
        for id_origen in ids_origen:
            # Recorre todos los nodos de la estacion de origen. Dependiendo si es normal o de transbordo tienen numeros diferentes
            g_actual[id_origen] = self.espera_inicial(id_origen, hora)
            # Metemos el nodo en la lista con su prioridad f = g + h, nos permite ordenar A* el algoritmo
            heapq.heappush(abierta, (g_actual[id_origen] + self.heuristica(id_origen, id_meta), id_origen))

        while abierta: # Mientras la lista abierta no esté vacía
            # Sacamos el nodo con menor f(n) de la lista abierta
            f_n, id_actual = heapq.heappop(abierta)
            if id_actual in cerrada: continue # Borrado perezoso mencionado abajo
            if id_actual in ids_destino:
                # Hemos llegado al destino, reconstruimos la ruta y la devolvemos
                return self.reconstruir_ruta(id_actual, precedido_por), g_actual[id_actual]
            cerrada.add(id_actual)
            estacion = self.red_metro.obtener_estacion(id_actual)
            if estacion is None:
                raise ValueError(f"No se encontró la estación con id_nodo {id_actual}") # Hemos llegado a un id_nodo que no corresponde a ninguna estación, error
            conexiones = estacion.conexiones
            for conexion in conexiones:
                id_vecino = conexion.estacion_destino.id_nodo
                if id_vecino in cerrada or (conexion.es_transbordo and nivel_de_accesibilidad < red_metro.obtener_estacion(id_vecino)):
                    continue # Saltamos el nodo ya visitado o el trasbordo no accesible
                g_tentativa = g_actual[id_actual] + self.coste_conexion(conexion, hora) # Calculamos la g tentativa del vecino actual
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
        return None # Si la lista abierta está vacía y no hemos alcanzado el destino, no existe un camino entre origen y destino       

    def reconstruir_ruta(self, id_destino: int, precedido_por: dict[int,int]) -> list[int]:
        ruta : list[int] = []
        id_actual = id_destino
        while id_actual in precedido_por: # Más eficiente que ver si está en precedido_por
            ruta.append(id_actual)
            id_actual = precedido_por[id_actual] # Vamos al predecesor     
        ruta.append(id_actual)
        ruta.reverse()
        return ruta


    # Vamos a definir la g(n)
    # Esta funcion nos deja ver cuando cuesta recorrer una arista, nos ayuda para ver cuanto sumar a g
    def coste_conexion(self, conexion, hora: time) -> float:
        # Si hay un transbordo, hay que ver a que linea cambia, luego la espera media de la hora en la que estamos
        # Luego devuelve la espera mas el tiempo que se tarda andando, que se guarda para cada conexion
        if conexion.es_transbordo:
            linea_destino = self.red_metro.lineas[conexion.estacion_destino.id_linea]
            return conexion.tiempo_segundos + linea_destino.espera_medio_segundos(hora)
        # Como no hay trasbordo, es simplemente un tramo
        return conexion.tiempo_segundos

    # no nos podemos olvidar que al llegar a la estacion de origen hay que esperar a que pase el tren, para ello usamos esta funcion
    # Coge un nodo y mira en que linea esta, luego devuelve la espera media de esa linea a esa hora
    def espera_inicial(self, id_nodo: int, hora: time) -> float:
        estacion = self.red_metro.estaciones[id_nodo]
        return self.red_metro.lineas[estacion.id_linea].espera_medio_segundos(hora)

    #Calculamos la distancia hasta la meta con la funcion que lleva de angulo a distancia y de distancia a tiempo
    # Miramos la manera mas rapida de llegar, osea con la velocidad maxima del metro
    def heuristica(self, id_estacion: int, ids_destino: int) -> float:
        e = self.red_metro.estaciones[id_estacion]
        meta = self.red_metro.estaciones[ids_destino]
        return tiempo_minimo(angulos_a_distancia(e.latitud, e.longitud, meta.latitud, meta.longitud))
    
    # El usuario puede elegir las estacion por nombre
    def rutaOptima(self, nombre_origen, nombre_destino, hora, nivel_accesibilidad) -> Optional[list[int]]:
        # Aqui transformamos los nombres de las estaciones pedidas en nodos, que es con lo que trabaja el grafo
        estacion_origen_id = self.red_metro.ids_estaciones(nombre_origen)
        estacion_destino_id = set(self.red_metro.ids_estaciones(nombre_destino))
        # Si alguna de las estaciones pedidas no existe lanza un error
        if not estacion_origen_id:
            raise ValueError(F"No existe la estacion de origen introducida {nombre_origen}")
        if not estacion_destino_id:
            raise ValueError(F"No existe la estacion de destino introducida {nombre_destino}")
        if red_metro.obtener_estacion(next(iter(estacion_origen_id))).nivel_accesibilidad < nivel_accesibilidad:
            raise ValueError(F"La estación de origen {nombre_origen} no cumple con el nivel de accesibilidad requerido")
        if red_metro.obtener_estacion(next(iter(estacion_destino_id))).nivel_accesibilidad < nivel_accesibilidad:
            raise ValueError(F"La estación de destino {nombre_origen} no cumple con el nivel de accesibilidad requerido")
        # Nos devuelve la supuesta ruta con coste 0, ya que si lanzamos el algoritmo con ambas estaciones igual
        # nos dara un valor diferente a cero, porque cuenta la espera inicial
        if nombre_origen == nombre_destino:
            return [estacion_origen_id[0]], 0.0
        return self.algoritmo(estacion_origen_id, estacion_destino_id, hora, nivel_accesibilidad)