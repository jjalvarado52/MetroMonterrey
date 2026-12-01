"""Pruebas del A*. Ejecutar desde la carpeta src con:  python prueba.py"""
from pathlib import Path

import algoritmo
from modelos import RedMetro, hora_a_minutos
from trenes import SimulacionTrenes

red = RedMetro(Path(__file__).parent / "datos.json")
simulacion = SimulacionTrenes(red)
buscador = algoritmo.Buscador_A_estrella(red, simulacion)
nombres = red.nombres_estaciones()


class SinHeuristica(algoritmo.Buscador_A_estrella):
    """Con h(n) = 0 el A* es Dijkstra, que siempre da el óptimo. Sirve de referencia."""
    def heuristica(self, id_estacion, ids_destino):
        return 0.0


dijkstra = SinHeuristica(red, simulacion)

# 1) Ejemplo concreto
res = buscador.rutaOptima("Talleres", "Santa Lucía", hora_a_minutos("08:00"), 0)
print(f"Talleres -> Santa Lucía: {res.tiempo_total_min:.1f} min, transbordos en {res.transbordos}, llegada {res.hora_llegada}")
print("  " + " -> ".join(res.nombres))

# 2) Para todos los pares y varias horas: el A* tiene que dar el mismo coste que Dijkstra (que es el óptimo)
errores = 0
expandidos_a, expandidos_d = 0, 0
for hora in ["06:30", "12:00", "23:30"]:
    m = hora_a_minutos(hora)
    for o in nombres:
        for d in nombres:
            if o == d:
                continue
            a, b = buscador.rutaOptima(o, d, m, 0), dijkstra.rutaOptima(o, d, m, 0)
            if abs(a.tiempo_total_seg - b.tiempo_total_seg) > 1e-6:
                errores += 1
                print("DISTINTO:", hora, o, d)
            expandidos_a += a.nodos_expandidos
            expandidos_d += b.nodos_expandidos
print(f"Pares comprobados con errores: {errores}")
print(f"Nodos expandidos en total: A* {expandidos_a} vs Dijkstra {expandidos_d}")

# 3) h(n) es consistente: h(n) <= c(n, m) + h(m) en todas las aristas y para cualquier destino
#    (c sin contar la espera, que solo puede sumar). Consistente => admisible => el A* da el óptimo.
inconsistencias = 0
for meta in red.estaciones.values():
    for n in red.estaciones.values():
        for c in n.conexiones:
            m = c.estacion_destino
            if buscador.heuristica(n.id_nodo, meta.id_nodo) > c.tiempo_segundos + buscador.heuristica(m.id_nodo, meta.id_nodo) + 1e-9:
                inconsistencias += 1
print(f"Aristas donde h no es consistente: {inconsistencias}")

# 4) Horas no válidas
for h in ["25:00", "8", "ab:cd", "12:60"]:
    try:
        hora_a_minutos(h)
        print("ERROR, se aceptó", h)
    except ValueError:
        pass
print("Validación de horas OK")
