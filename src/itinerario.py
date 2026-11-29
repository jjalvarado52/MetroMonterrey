"""Panel de la izquierda con las instrucciones del viaje, al estilo de Google Maps.

La ruta del A* es una lista de nodos; aquí la partimos en tramos (un tramo = ir en una línea sin cambiar)
y montamos el HTML. Cada fila tiene tres columnas: la hora, la "vía" (la barra vertical del color de la
línea, punteada en gris cuando toca andar) y el texto.
"""
from dataclasses import dataclass
from html import escape

from algoritmo import Ruta
from modelos import Estacion, minutos_a_hora, TIEMPO_TRANSBORDO_SEG
from trenes import SimulacionTrenes
from modelos import RedMetro

CSS_ITINERARIO = """
.itin { width: 100%; font-size: 14px; }
.itin .fila { display: grid; grid-template-columns: 44px 28px 1fr; align-items: center; min-height: 30px; }
.itin .fila.grande { min-height: 48px; }
.itin .hora { font-size: 12px; color: #555; text-align: right; padding-right: 6px; }
.itin .info { padding: 6px 0 6px 8px; }
.itin .nombre { font-weight: 600; }
.itin .grande .nombre { font-size: 15px; }
.itin .sub { font-size: 12px; color: #666; }

/* la vía: una mitad de arriba y otra de abajo, así en un transbordo cada mitad puede ser de un color */
.itin .via { position: relative; align-self: stretch; }
.itin .via span { position: absolute; left: 11px; width: 6px; }
.itin .via .arriba { top: 0; height: 50%; }
.itin .via .abajo { top: 50%; bottom: 0; }
.itin .via .entera { top: 0; bottom: 0; }
.itin .via .andando { left: 12px; width: 4px; background: repeating-linear-gradient(to bottom, #9e9e9e 0 4px, transparent 4px 8px); }
.itin .via .punto { left: 50%; top: 50%; transform: translate(-50%, -50%); width: 16px; height: 16px;
                    border-radius: 50%; background: white; border: 4px solid; box-sizing: border-box; }
.itin .via .puntito { left: 50%; top: 50%; transform: translate(-50%, -50%); width: 10px; height: 10px;
                      border-radius: 50%; background: white; border: 2px solid; box-sizing: border-box; }

.itin .badge { color: white; font-weight: bold; border-radius: 4px; padding: 1px 6px; margin-right: 4px; }
.itin .badge.amarilla { color: #333; }
.itin details summary { list-style: none; cursor: pointer; }
.itin details summary::-webkit-details-marker { display: none; }
.itin .flecha { display: inline-block; transition: transform .2s; font-size: 18px; vertical-align: middle; color: #666; }
.itin details[open] .flecha { transform: rotate(90deg); }
.itin .material-icons.peq { font-size: 16px; vertical-align: middle; color: #666; }
"""


@dataclass
class Tramo:
    id_linea: int
    hacia: str                  # cabecera hacia la que va el tren (lo que pone en el andén)
    estaciones: list[Estacion]
    tiempos: list[float]        # g de cada estación (segundos desde la hora de salida)


def partir_en_tramos(res: Ruta, simulacion: SimulacionTrenes) -> list[Tramo]:
    """Parte la ruta en tramos: cada vez que cambia la línea empieza un tramo nuevo.
    Usa res.tiempos (la g de cada estación, que devuelve el A*) para poner las horas."""
    tramos: list[Tramo] = []
    for e, t in zip(res.estaciones, res.tiempos):
        if tramos and tramos[-1].id_linea == e.id_linea:
            tramos[-1].estaciones.append(e)
            tramos[-1].tiempos.append(t)
        else:
            tramos.append(Tramo(e.id_linea, "", [e], [t]))
    for tramo in tramos:
        tramo.hacia = direccion(simulacion, tramo.id_linea, tramo.estaciones[0].nombre, tramo.estaciones[-1].nombre)
    return tramos


def direccion(simulacion: SimulacionTrenes, id_linea: int, desde: str, hasta: str) -> str:
    """Hacia qué cabecera va el tren que hay que coger (lo que pone en el andén del metro).
    Miramos los dos sentidos de la línea y nos quedamos con el que pasa antes por 'desde' que por 'hasta'."""
    for rec in simulacion.recorridos:
        if rec.id_linea == id_linea:
            nombres = [e.nombre for e in rec.estaciones]
            if nombres.index(desde) < nombres.index(hasta):
                return rec.hacia
    return "?"

""" Cubierta por espera_tramo a partir de ahora
def espera_primer_tren(res: Ruta, tramos: list[Tramo], simulacion: SimulacionTrenes) -> float:
    Segundos que hay que esperar en el origen hasta que pasa el tren que tenemos que coger.

    El A* usa una espera media (la mitad de la frecuencia) porque no sabe cuándo pasa cada tren.
    Aquí miramos en la simulación el próximo tren de verdad: el de la línea y la dirección del
    primer tramo, a la hora de salida. Es el mismo tren que se ve moverse en el mapa.
    primero = tramos[0]
    segundos_salida = res.hora_salida_min * 60
    for id_linea, hacia, espera in simulacion.proximos_trenes(primero.estaciones[0].nombre, segundos_salida):
        if id_linea == primero.id_linea and hacia == primero.hacia and espera is not None:
            return espera
    # si la simulación no tiene ningún tren (p. ej. ya no pasan más hoy), nos quedamos con la espera media del A*
    return primero.tiempos[0]
"""

def espera_tramo(tramo: Tramo) -> float: # Devuelve la espera en segundos
    if len(tramo.estaciones) < 2: return 0.0
    salto = RedMetro.tiempo_tramo(tramo.estaciones[0], tramo.estaciones[1])
    # Medida de protección, nunca debe de ser menos de 0 realmente
    return max(0.0, (tramo.tiempos[1] - tramo.tiempos[0] - salto))


def html_itinerario(res: Ruta, tramos: list[Tramo], colores: dict[int, str]) -> str:
    """Monta el HTML del panel: un resumen arriba y debajo el viaje paso a paso
    (origen, qué tren coger, transbordos andando y llegada).
    espera_inicial: segundos hasta que pasa el primer tren (ver espera_primer_tren)."""
    # Los tiempos del A* (res.tiempos) empiezan con la espera media. La cambiamos por la espera real,
    # así que todas las horas de después se mueven lo mismo: 'desfase' segundos (puede ser negativo)
    hora = lambda segundos: minutos_a_hora(res.hora_salida_min + segundos/ 60)
    # Pequeña modificación para notar las líneas de buses con una B al principio en vez de L
    badge = lambda l: f'<span class="badge{" amarilla" if l == 1 else ""}" style="background:{colores[l]}">{"B" if l >= 100 else "L"}{l}</span>'

    def fila(clase: str, t: str, via: str, info: str) -> str:
        # una fila del panel: hora | trozo de vía | texto
        return f'<div class="fila {clase}"><div class="hora">{t}</div><div class="via">{via}</div><div class="info">{info}</div></div>'

    def media(clase: str, color: str | None) -> str:
        # media vía (arriba o abajo): de color si vamos en tren, punteada si vamos andando, nada si no hay
        if color is None:
            return ""
        if color == "andando":
            return f'<span class="{clase} andando"></span>'
        return f'<span class="{clase}" style="background:{color}"></span>'

    partes = []
    # resumen de arriba: tiempo, hora de llegada y las líneas que se cogen
    lineas = ' <span class="material-icons peq">chevron_right</span> '.join(badge(t.id_linea) for t in tramos)
    n_transbordos = len(tramos) - 1
    # Tiempo total = espera hasta el primer tren + trayecto (todo lo demás: viajes, transbordos y sus esperas).
    # Redondeamos el total y la espera, y el trayecto es lo que queda: así las dos partes siempre suman el total
    espera_inicial = espera_tramo(tramos[0])
    total_min = round(res.tiempo_total_seg / 60)
    espera_min = round(espera_inicial / 60)
    trayecto_min = total_min - espera_min
    partes.append(
        f'<div style="margin-bottom:10px"><div style="font-size:20px;font-weight:bold">{total_min} min</div>'
        f'<div class="sub"><span class="material-icons peq">schedule</span> {espera_min} min de espera '
        f'+ {trayecto_min} min de trayecto</div>'
        f'<div class="sub">Llegada a las {hora(res.tiempo_total_seg)} · '
        f'{"sin transbordos" if n_transbordos == 0 else f"{n_transbordos} transbordo" + ("s" if n_transbordos > 1 else "")}</div>'
        f'<div style="margin-top:6px">{lineas}</div></div>')

    for i, tramo in enumerate(tramos):
        color = colores[tramo.id_linea]
        primera, ultima = tramo.estaciones[0], tramo.estaciones[-1]

        # estación donde se coge el tren (el origen, o la del transbordo ya en el andén de la nueva línea)
        if i == 0:
            # el origen va con la hora de salida tal cual (no se mueve con el desfase: es cuando llegas tú al andén)
            partes.append(fila("grande", minutos_a_hora(res.hora_salida_min), media("abajo", color) + f'<span class="punto" style="border-color:{color}"></span>',
                               f'<div class="nombre">{escape(primera.nombre)}</div><div class="sub">Origen</div>'))
        else:
            vehiculo_parada = "Parada" if tramo.id_linea >= 100 else "Andén"
            partes.append(fila("grande", hora(tramo.tiempos[0]), media("arriba", "andando") + media("abajo", color) + f'<span class="punto" style="border-color:{color}"></span>',
                               f'<div class="nombre">{escape(primera.nombre)}</div><div class="sub">{vehiculo_parada} de la línea {tramo.id_linea}</div>'))
        # cabecera del tramo: qué tren coger y hacia dónde, y las paradas intermedias plegadas
        espera = espera_tramo(tramo)
        salida_vehiculo = tramo.tiempos[0] + espera
        n_paradas = len(tramo.estaciones) - 1
        viaje = (tramo.tiempos[-1] - salida_vehiculo) / 60
        intermedias = "".join(
            fila("", hora(t), media("entera", color) + f'<span class="puntito" style="border-color:{color}"></span>',
                 f'<span style="font-size:13px">{escape(e.nombre)}</span>')
            for e, t in zip(tramo.estaciones[1:-1], tramo.tiempos[1:-1]))
        if i == 0:
            # en el origen sabemos cuándo pasa el tren (simulación), así que damos la hora exacta
            if espera_inicial < 60:
                texto_espera = f"Tu tren está llegando ({hora(salida_vehiculo)})"
            else:
                texto_espera = f"Tu tren pasa a las <b>{hora(salida_vehiculo)}</b> · {espera/60:.0f} min de espera"
        else:
            # en los transbordos seguimos con la espera media que usa el A*
            texto_espera = f"Espera aprox. {espera / 60:.0f} min"
        cabecera = fila("", "", media("entera", color),
                        f'<div>{badge(tramo.id_linea)} Dirección <b>{escape(tramo.hacia)}</b></div>'
                        f'<div class="sub">{texto_espera}</div>'
                        f'<div class="sub"><span class="material-icons flecha">chevron_right</span>'
                        f'{viaje:.0f} min ({n_paradas} parada{"s" if n_paradas != 1 else ""})</div>')
        if intermedias:
            partes.append(f'<details><summary>{cabecera}</summary>{intermedias}</details>')
        else:
            partes.append(cabecera.replace('<span class="material-icons flecha">chevron_right</span>', ""))

        # estación donde se baja: el destino, o un transbordo
        if i == len(tramos) - 1:
            partes.append(fila("grande", hora(tramo.tiempos[-1]), media("arriba", color) + f'<span class="punto" style="border-color:{color}"></span>',
                               f'<div class="nombre">{escape(ultima.nombre)}</div><div class="sub">Llegada</div>'))
        else:
            siguiente = tramos[i + 1]
            partes.append(fila("grande", hora(tramo.tiempos[-1]), media("arriba", color) + media("abajo", "andando") + f'<span class="punto" style="border-color:{color}"></span>',
                               f'<div class="nombre">{escape(ultima.nombre)}</div><div class="sub">Bájate aquí para hacer transbordo</div>'))
            partes.append(fila("", "", media("entera", "andando"),
                               f'<div class="sub"><span class="material-icons peq">directions_walk</span> '
                               f'Transbordo a la {badge(siguiente.id_linea)} · unos {TIEMPO_TRANSBORDO_SEG / 60:.0f} min andando</div>'))

    return '<div class="itin">' + "".join(partes) + "</div>"
