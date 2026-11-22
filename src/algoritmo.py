from typing import Optional
from .modelos import RedMetro
import heapq

class Buscador_A_estrella:
    def __init__(self, red_metro: RedMetro):
        self.red_metro = red_metro

    def algoritmo(self, id_origen: int, id_destino: int, nivel_de_accesibilidad: int) -> Optional[list[int]]:
        # Implementación del algoritmo A* para encontrar la ruta óptima en el grafo
        # Retorna una lista de id_nodo que representa la ruta encontrada.
        
        # Declaramos la lista abierta que será una lista por prioridad (heapq) y 
        # la cerrada que será un conjunto (nos interesa estudiar la pertenencia)
        abierta: list[tuple[float, int]] = [] # La clave es la función f(n) (coste total estimado)
        g_actual: dict[int, float] = {} # Aquí guardamos el coste acumulado para cada nodo conocido g(n)
        precedido_por: dict[int,int] = {} # Guardamos qué nodo precede al actual en la ruta más corta encontrada
        cerrada: set[int] = set()
        heapq.heappush(abierta,(self.heuristica(id_origen, id_destino), id_origen)) # Inicializamos la lista abierta con el nodo origen y su valor f(n)
        g_actual[id_origen] = 0 # La distancia recorrida hasta el origen es 0 
        while abierta: # Mientras la lista abierta no esté vacía
            # Sacamos el nodo con menor f(n) de la lista abierta
            f_n, id_actual = heapq.heappop(abierta)
            if id_actual in cerrada: continue # Borrado perezoso mencionado abajo
            if id_actual == id_destino:
                # Hemos llegado al destino, reconstruimos la ruta y la devolvemos
                return self.reconstruir_ruta(id_origen, id_destino, precedido_por)
            cerrada.add(id_actual)
            estacion = self.red_metro.obtener_estacion(id_actual)
            if estacion is None:
                raise ValueError(f"No se encontró la estación con id_nodo {id_actual}") # Hemos llegado a un id_nodo que no corresponde a ninguna estación, error
            conexiones = estacion.conexiones
            for conexion in conexiones:
                id_vecino = conexion.estacion_destino.id_nodo
                if id_vecino in cerrada or conexion.estacion_destino.nivel_de_accesibilidad < nivel_de_accesibilidad:
                    continue # Saltamos el nodo si ya ha sido visitado o el nivel de accesibilidad es inferior al requerido
                g_tentativa = g_actual[id_actual] + conexion.tiempo_segundos # Calculamos la g tentativa del vecino actual
                # Si no conocíamos ningún camino al nodo vecino (no hemos registrado su peso en g) o este camino es mejor
                if id_vecino not in g_actual or g_tentativa < g_actual[id_vecino]: #
                    # Añadimos el nodo vecino a la lista abierta con su nuevo f(n) y registramos/actualizamos el valor de g.
                    # Si ya conocíamos un camino hasta este nodo y por tanto ya había un par en la lista abieta que lo tenía como valor,
                    # no es eficiente borrarlo ahora (tendríamos que recorrer la lista linealmente), por lo que aplicamos borrado perezoso
                    # dado que el algoritmo nos garantiza que saldrá antes de la lista abierta el que tiene menor f(n), por tanto se omitirá
                    # eficientemente al hacer la comprobación "if id_vecino in cerrada"
                    heapq.heappush(abierta, (g_tentativa + self.heuristica(id_vecino, id_destino), id_vecino))
                    g_actual[id_vecino] = g_tentativa
                    precedido_por[id_vecino] = id_actual # En la mejor ruta encontrada hasta ahora hasta id_vecino, le precede id_actual
        return None # Si la lista abierta está vacía y no hemos alcanzado el destino, no existe un camino entre origen y destino       

    def reconstruir_ruta(self, id_origen: int, id_destino: int, precedido_por: dict[int,int]) -> list[int]:
        ruta : list[int] = []
        id_actual = id_destino
        while id_actual != id_origen: # Más eficiente que ver si está en precedido_por
            ruta.append(id_actual)
            id_actual = precedido_por[id_actual] # Vamos al predecesor     
        ruta.append(id_origen)
        ruta.reverse()
        return ruta
         
    def heuristica(self, id_estacion: int, id_destino: int) -> float:
        # Distancia euclídea entre las estaciones / velocidad maxima del metro por ejemplo
        est_act = self.red_metro.obtener_estacion(id_estacion)
        est_dest = self.red_metro.obtener_estacion(id_destino) 
        return ((est_act.longitud - est_dest.longitud)**2 + (est_act.longitud - est_dest.longitud)**2) ** 0.5
        
    def rutaOptima(self, id_origen: int, id_destino: int) -> Optional[list[int]]:
        # Habría que cambiar los pesos en el grafo en caso de que contemplemos situaciones que provoquen retrasos (clima etc)
        return self.algoritmo(id_origen, id_destino)