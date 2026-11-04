class Buscador_A_estrella:
    def __init__(self, red_metro: RedMetro):
        self.red_metro = red_metro

    def algoritmo(self, id_nodo_inicio: int, id_nodo_fin: int) -> list[int]:
        # Implementación del algoritmo A* para encontrar la ruta óptima en el grafo
        # Retorna una lista de id_nodo que representa la ruta encontrada.
        ...
    
    def heuristica(self, estacion_actual: Estacion, estacion_objetivo: Estacion) -> float:
        # Distancia euclídea entre las estaciones / velocidad maxima del metro por ejemplo
        ...

    def rutaOptima(self, id_nodo_inicio: int, id_nodo_fin: int) -> list[int]:
        # Habría que cambiar los pesos en el grafo para ajustar la ruta a las necesidades del usuario (ascensor etc.)
        return self.algoritmo(id_nodo_inicio, id_nodo_fin)