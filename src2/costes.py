import math

"""Este documento nos ayuda como una caja de herramientas, para guardar constantes
y para convertir coordenadas en distancia y luego en segundos tambien. 
Importamos este documento a los otros para sacar sus funciones y constantes mas comodamente"""

"""Primero vamos a definir las constantes que necesitamos"""
# Primero el radio medio de la tierra en metros, lo necesitamos para pasar los grados a distancias
radio_tierra: float = 6_371_000.0
# Segundo la velocidad media del metro, es la media contanto con las paradas y todo
velocidad_media = 30
# Tercero tenemos la velocidad punta/maxima del trem, sin contar paradas ni nada
velocidad_maxima = 80
# Por ultimo necesitamos cuanto se tarda en un trasbordo, lo que se tarda en pasar de un anden a otro
tiempo_transbordo = 120

# Calculamos la distancia en linea recta sobre la superficie de la tierra
def angulos_a_distancia(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    diff_p = p2-p1
    l = math.radians(lon2 - lon1)
    angulo = math.sin(diff_p/2)**2 + math.cos(p1) * math.cos(p2) * math.sin(l/2)**2
    distancia = 2 * radio_tierra * math.asin(math.sqrt(angulo))
    return distancia

# Para el tiempo del tramo dividimos la distancia por la velocidad media
def tiempo_tramo(distancia_media: float) -> float:
    tiempo1 = distancia_media / (velocidad_media/3.6)
    return tiempo1
# Como la velocidad esta en km/h dividimos por 3.6, para pasarlo a m/s

# Aqui sacamos el tiempo minimo entre dos estaciones, osea lo mismo pero con la velocidad maxima
def tiempo_minimo(distancia_media: float) -> float:
    tiempo2 = distancia_media / (velocidad_maxima/3.6)
    return tiempo2