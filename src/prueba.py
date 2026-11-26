"""Pruebas del A*. Ejecutar desde la raíz del proyecto con:  python -m src.prueba"""
from pathlib import Path

import src.algoritmo as algoritmo
from src.modelos import RedMetro, hora_a_minutos

red = RedMetro(Path(__file__).parent / "datos.json")
buscador = algoritmo.Buscador_A_estrella(red)
nombres = red.nombres_estaciones()


class SinHeuristica(algoritmo.Buscador_A_estrella):
    """Con h(n) = 0 el A* es Dijkstra, que siempre da el óptimo. Sirve de referencia."""
    def heuristica(self, estacion):
        return 0.0


dijkstra = SinHeuristica(red)

# 1) Ejemplo concreto
res = buscador.buscar("Talleres", "Santa Lucía", hora_a_minutos("08:00"))
print(f"Talleres -> Santa Lucía: {res.tiempo_total_min:.1f} min, transbordos en {res.transbordos}, llegada {res.hora_llegada}")
print("  " + " -> ".join(res.nombres))

# 2) Para todos los pares y varias horas: el A* da el mismo coste que Dijkstra (óptimo) y expande menos nodos
errores = 0
exp_a, exp_d = 0, 0
for hora in ["06:30", "12:00", "23:30"]:
    m = hora_a_minutos(hora)
    for o in nombres:
        for d in nombres:
            if o == d:
                continue
            a, b = buscador.buscar(o, d, m), dijkstra.buscar(o, d, m)
            if a is None and b is None:
                continue  # los dos coinciden: no hay ruta (p. ej. el transbordo sería después del cierre)
            if a is None or b is None or abs(a.tiempo_total_seg - b.tiempo_total_seg) > 1e-6:
                errores += 1
                print("DISTINTO:", hora, o, d)
            else:
                exp_a += a.nodos_expandidos
                exp_d += b.nodos_expandidos
print(f"Pares comprobados con errores: {errores}")
print(f"Nodos expandidos en total: A* {exp_a} vs Dijkstra {exp_d}")

# 3) h(n) es consistente: h(n) <= c(n, m) + h(m) en todas las aristas y para cualquier destino.
#    (c sin contar la espera, que solo puede sumar). Consistente => admisible => el A* da el óptimo.
inconsistencias = 0
for d in nombres:
    buscador.destinos = red.estaciones_por_nombre[d]
    for n in red.estaciones.values():
        for c in n.conexiones:
            if buscador.heuristica(n) > c.tiempo_segundos + buscador.heuristica(c.estacion_destino) + 1e-9:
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
