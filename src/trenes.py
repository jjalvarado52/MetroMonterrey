"""Simulación de por dónde van los trenes.

No hay horarios reales, así que nos los inventamos a partir de las frecuencias del JSON:
desde las 05:00 sale un tren de cada cabecera, y el siguiente sale cuando toca según la
frecuencia de ese momento (en hora punta salen más seguidos). Cada tren recorre la línea
con los mismos tiempos entre estaciones que usa el A*, así que lo que se ve en el mapa y
lo que calcula el algoritmo cuadran.
"""
from bisect import bisect_left
from dataclasses import dataclass
from datetime import time
from modelos import RedMetro, Estacion, Conexion, TramoHorario, APERTURA_MIN, CIERRE_MIN

@dataclass
class TrenEnMarcha:
    id_tren: str        # p. ej. "1-ida-37": línea, sentido y número de salida del día
    id_linea: int
    hacia: str          # nombre de la cabecera a la que va
    latitud: float
    longitud: float


class Recorrido:
    """Una línea en un sentido: lista ordenada de estaciones y a qué segundo llega el tren a cada una."""

    def __init__(self, id_linea: int, estaciones: list[Estacion], sentido: str, red: RedMetro):
        self.id_linea = id_linea
        self.estaciones = estaciones
        self.sentido = sentido
        self.hacia = estaciones[-1].nombre
        self.llegadas = [0.0]  # segundos desde que sale de la cabecera hasta cada estación
        for a, b in zip(estaciones, estaciones[1:]):
            self.llegadas.append(self.llegadas[-1] + red.tiempo_tramo(a, b))
        self.duracion = self.llegadas[-1]

    def posicion(self, segundos_en_marcha: float) -> tuple[float, float]:
        """Dónde está el tren tras llevar ese tiempo andando. Entre dos estaciones lo ponemos en línea recta."""
        i = max(bisect_left(self.llegadas, segundos_en_marcha) - 1, 0)
        i = min(i, len(self.estaciones) - 2)
        a, b = self.estaciones[i], self.estaciones[i + 1]
        tramo = self.llegadas[i + 1] - self.llegadas[i]
        t = min(max((segundos_en_marcha - self.llegadas[i]) / tramo, 0.0), 1.0)
        return a.latitud + (b.latitud - a.latitud) * t, a.longitud + (b.longitud - a.longitud) * t


class SimulacionTrenes:
    def __init__(self, red: RedMetro):
        self.red = red
        self.recorridos: list[Recorrido] = []
        for id_linea in red.lineas:
            orden = self.ordenar_linea(id_linea)
            self.recorridos.append(Recorrido(id_linea, orden, "ida", red))
            self.recorridos.append(Recorrido(id_linea, orden[::-1], "vuelta", red))
        """ Vinculamos cada objeto conexión con su recorrido correspondiente para así consultar
        fácilmente el tiempo de espera para el siguiente tren en la dirección asociada a esa conexión.
        Además, con el mismo fin añadimos el indice de su parada de origen en el recorrido, ambos
        atributos se utilizan en tiempo espera para realizar la consulta de forma eficiente."""
        for rec in self.recorridos:
            for i, (a, b) in enumerate(zip(rec.estaciones, rec.estaciones[1:])):
                for conexion in a.conexiones:
                    if not conexion.es_transbordo and conexion.estacion_destino == b:
                        conexion.recorrido = rec
                        conexion.indice_parada = i
                        break      
        # horas de salida desde cabecera; van por línea porque cada una tiene sus frecuencias
        self.salidas = {id_linea: self.horas_de_salida(id_linea) for id_linea in red.lineas}

    def ordenar_linea(self, id_linea: int) -> list[Estacion]:
        """Recorre la línea de una punta a la otra. La cabecera es la estación con un solo vecino de su línea."""
        vecinos = lambda e: [c.estacion_destino for c in e.conexiones if not c.es_transbordo]
        nodos = [e for e in self.red.estaciones.values() if e.id_linea == id_linea]
        actual = next((e for e in nodos if len(vecinos(e)) == 1), None)
        if actual is None:
            detalle = [(e.nombre, len(vecinos(e))) for e in nodos]
            raise ValueError(f"La línea {id_linea} no tiene cabecera (1 vecino). Nodos: {detalle}")
        actual = next(e for e in nodos if len(vecinos(e)) == 1)
        orden, anterior = [actual], None
        while True:
            siguientes = [v for v in vecinos(actual) if v != anterior]
            if not siguientes:
                return orden
            anterior, actual = actual, siguientes[0]
            orden.append(actual)

    def horas_de_salida(self, id_linea: int) -> list[float]:
        """Segundos del día a los que sale un tren de cada cabecera."""
        linea = self.red.lineas[id_linea]
        salidas, t = [], APERTURA_MIN * 60  # t = segundos desde las 00:00; el primer tren sale al abrir
        while t < CIERRE_MIN * 60:
            salidas.append(t)
            # el siguiente tren sale cuando toque según la frecuencia de esa hora.
            # intervalo_segundos (de modelos.py) pide un datetime.time, así que pasamos los segundos a hora:minuto
            hora = time(int(t // 3600), int(t % 3600 // 60))
            t += linea.intervalo_segundos(hora)
        return salidas

    def proximos_trenes(self, nombre: str, segundos_del_dia: float) -> list[tuple[int, str, float | None]]:
        """Para una estación: (línea, hacia dónde va, segundos que faltan) del próximo tren en cada sentido.
        Los segundos son None si ya no pasan más trenes hoy."""
        resultado = []
        for rec in self.recorridos:
            for i, e in enumerate(rec.estaciones[:-1]):  # en la última estación del sentido el tren ya no sale hacia allí
                if e.nombre != nombre:
                    continue
                # el tren que sale de cabecera a la hora 's' pasa por aquí a la hora s + llegadas[i]
                salidas = self.salidas[rec.id_linea]
                k = bisect_left(salidas, segundos_del_dia - rec.llegadas[i])
                espera = salidas[k] + rec.llegadas[i] - segundos_del_dia if k < len(salidas) else None
                resultado.append((rec.id_linea, rec.hacia, espera))
        return resultado

    # Método principalmente para su uso en el algoritmo (tiempo de espera hasta el próximo tren en una dirección concreta)
    def tiempo_espera(self, conexion : Conexion, segundos_del_dia: float) -> float:
        if conexion.recorrido is None: raise ValueError(F"se ha pedido tiempo de espera de la conexion {conexion}, que no tiene Recorrido asociado")
        salidas = self.salidas[conexion.recorrido.id_linea]
        k = bisect_left(salidas, segundos_del_dia - conexion.recorrido.llegadas[conexion.indice_parada])
        # No quedan más salidas, ya ha pasado el último tren
        if k >= len(salidas):
            return -1
        return salidas[k] + conexion.recorrido.llegadas[conexion.indice_parada] - segundos_del_dia


    def trenes_en_marcha(self, segundos_del_dia: float) -> list[TrenEnMarcha]:
        """Todos los trenes que están circulando ahora mismo, con su posición."""
        trenes = []
        for rec in self.recorridos:
            salidas = self.salidas[rec.id_linea]
            # solo nos interesan los que han salido hace menos de lo que se tarda en hacer la línea
            desde = bisect_left(salidas, segundos_del_dia - rec.duracion)
            for k in range(desde, len(salidas)):
                en_marcha = segundos_del_dia - salidas[k]
                if en_marcha < 0:
                    break
                lat, lon = rec.posicion(en_marcha)
                trenes.append(TrenEnMarcha(f"{rec.id_linea}-{rec.sentido}-{k}", rec.id_linea, rec.hacia, lat, lon))
        return trenes
