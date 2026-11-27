"""Panel de la izquierda con las instrucciones del viaje, al estilo de Google Maps.

La ruta del A* es una lista de nodos; aquí la partimos en tramos (un tramo = ir en una línea sin cambiar)
y montamos el HTML. Cada fila tiene tres columnas: la hora, la "vía" (la barra vertical del color de la
línea, punteada en gris cuando toca andar) y el texto.
"""
from dataclasses import dataclass
from html import escape

from .algoritmo import Ruta
from .modelos import Estacion, minutos_a_hora, TIEMPO_TRANSBORDO_SEG
from .trenes import SimulacionTrenes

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
    # buscamos el sentido de la línea en el que 'desde' va antes que 'hasta'
    for rec in simulacion.recorridos:
        if rec.id_linea == id_linea:
            nombres = [e.nombre for e in rec.estaciones]
            if nombres.index(desde) < nombres.index(hasta):
                return rec.hacia
    return "?"


def html_itinerario(res: Ruta, tramos: list[Tramo], colores: dict[int, str]) -> str:
    hora = lambda segundos: minutos_a_hora(res.hora_salida_min + segundos / 60)
    badge = lambda l: f'<span class="badge{" amarilla" if l == 1 else ""}" style="background:{colores[l]}">L{l}</span>'

    def fila(clase: str, t: str, via: str, info: str) -> str:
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
    partes.append(
        f'<div style="margin-bottom:10px"><div style="font-size:20px;font-weight:bold">{res.tiempo_total_min:.0f} min</div>'
        f'<div class="sub">Llegada a las {res.hora_llegada} · '
        f'{"sin transbordos" if n_transbordos == 0 else f"{n_transbordos} transbordo" + ("s" if n_transbordos > 1 else "")}</div>'
        f'<div style="margin-top:6px">{lineas}</div></div>')

    for i, tramo in enumerate(tramos):
        color = colores[tramo.id_linea]
        primera, ultima = tramo.estaciones[0], tramo.estaciones[-1]

        # estación donde se coge el tren (el origen, o la del transbordo ya en el andén de la nueva línea)
        if i == 0:
            partes.append(fila("grande", hora(0), media("abajo", color) + f'<span class="punto" style="border-color:{color}"></span>',
                               f'<div class="nombre">{escape(primera.nombre)}</div><div class="sub">Origen</div>'))
        else:
            llegada_anden = tramos[i - 1].tiempos[-1] + TIEMPO_TRANSBORDO_SEG
            partes.append(fila("grande", hora(llegada_anden), media("arriba", "andando") + media("abajo", color) + f'<span class="punto" style="border-color:{color}"></span>',
                               f'<div class="nombre">{escape(primera.nombre)}</div><div class="sub">Andén de la línea {tramo.id_linea}</div>'))

        # cabecera del tramo: qué tren coger y hacia dónde, y las paradas intermedias plegadas
        espera = tramo.tiempos[0] - (0 if i == 0 else tramos[i - 1].tiempos[-1] + TIEMPO_TRANSBORDO_SEG)
        n_paradas = len(tramo.estaciones) - 1
        viaje = (tramo.tiempos[-1] - tramo.tiempos[0]) / 60
        intermedias = "".join(
            fila("", hora(t), media("entera", color) + f'<span class="puntito" style="border-color:{color}"></span>',
                 f'<span style="font-size:13px">{escape(e.nombre)}</span>')
            for e, t in zip(tramo.estaciones[1:-1], tramo.tiempos[1:-1]))
        cabecera = fila("", "", media("entera", color),
                        f'<div>{badge(tramo.id_linea)} Dirección <b>{escape(tramo.hacia)}</b></div>'
                        f'<div class="sub">Espera aprox. {espera / 60:.0f} min</div>'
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
