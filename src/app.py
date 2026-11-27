import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from nicegui import ui

import algoritmo
import modelos
from trenes import SimulacionTrenes
from itinerario import CSS_ITINERARIO, partir_en_tramos, html_itinerario

# La red se carga una sola vez y no se modifica, así que se puede compartir entre todos los usuarios
redmetro = modelos.RedMetro(Path(__file__).parent / "datos.json")
simulacion = SimulacionTrenes(redmetro)  # horarios inventados a partir de las frecuencias, ver trenes.py

COLORES = {1: "#f2c200", 2: "#2E9E44", 3: "#D62828"}  # TODO: el color en el JSON es muy redundante y si esta escrito en español, aun mas

# El círculo blanco con el borde del color de la línea. El icono "subway" viene con la fuente de iconos de NiceGUI
CSS_ICONOS = """
.icono-estacion {
    width: 100%; height: 100%; box-sizing: border-box;
    border-radius: 50%; border: 3px solid; background: white;
    display: flex; align-items: center; justify-content: center;
    box-shadow: 0 1px 3px rgba(0,0,0,.4); cursor: pointer;
}
.icono-estacion i { font-size: 13px; color: #333; }
.icono-estacion.transbordo i { font-size: 17px; }
.icono-estacion:hover { transform: scale(1.2); }
.icono-tren {
    width: 100%; height: 100%; box-sizing: border-box; border-radius: 6px; border: 2px solid white;
    display: flex; align-items: center; justify-content: center; box-shadow: 0 1px 4px rgba(0,0,0,.6);
}
.icono-tren i { font-size: 14px; color: white; }
"""


def ahora(hora_monterrey: bool = True) -> datetime:
    # la app es para gente de Monterrey, así que por defecto usamos su hora. Se puede cambiar a la del
    # ordenador porque desde España por la mañana allí es de madrugada y el metro está cerrado (útil en la presentación).
    # En Windows hace falta 'pip install tzdata' para la zona de Monterrey; si no está, tiramos de la hora local
    if hora_monterrey:
        try:
            return datetime.now(ZoneInfo("America/Monterrey"))
        except ZoneInfoNotFoundError:
            pass
    return datetime.now()


def segundos_del_dia(momento: datetime) -> int:
    return momento.hour * 3600 + momento.minute * 60 + momento.second


def html_icono(nombre: str) -> str:
    #El divIcon de Leaflet para una estación, en JS (por eso se devuelve como texto)
    colores = [COLORES[l] for l in redmetro.lineas_de(nombre)]
    if len(colores) == 1:
        clase, tam = "icono-estacion", 22
        estilo = f"border-color: {colores[0]};"
    else:
        # estación de transbordo: un poco más grande y el borde mitad de un color, mitad del otro
        clase, tam = "icono-estacion transbordo", 28
        estilo = (f"border-color: transparent; background: linear-gradient(white, white) padding-box, "
                  f"linear-gradient(90deg, {colores[0]} 50%, {colores[1]} 50%) border-box;")
    html = f'<div class="{clase}" style="{estilo}"><i class="material-icons">subway</i></div>'
    # className vacío para quitar el cuadrado blanco que Leaflet pone por defecto; los anchor centran el icono en la estación
    return (f"L.divIcon({{className: '', html: {json.dumps(html)}, iconSize: [{tam}, {tam}], "
            f"iconAnchor: [{tam // 2}, {tam // 2}], popupAnchor: [0, -{tam // 2}], tooltipAnchor: [0, -{tam // 2}]}})")


def html_popup(nombre: str, momento: datetime) -> str:
    """Lo que sale al pinchar en una estación: cuándo llega el próximo tren en cada sentido."""
    segundos = segundos_del_dia(momento)
    filas = ""
    for id_linea, hacia, espera in simulacion.proximos_trenes(nombre, segundos):
        if espera is None:
            texto = "sin más trenes hoy" if segundos >= modelos.APERTURA_MIN * 60 else "abre a las 05:00"
        else:
            minutos = int(espera // 60)
            texto = "<b>llegando</b>" if minutos == 0 else f"<b>{minutos} min</b>"
        filas += (f'<div style="margin-top:4px; display:flex; justify-content:space-between; gap:12px">'
                  f'<span><span style="background:{COLORES[id_linea]};color:white;border-radius:4px;'
                  f'padding:0 5px;font-weight:bold">L{id_linea}</span> → {hacia}</span><span>{texto}</span></div>')
    return (f'<div style="font-size:14px"><b>{nombre}</b>{filas}'
            f'<div style="color:gray;font-size:11px;margin-top:6px">Aprox. · son las {momento:%H:%M}</div></div>')


def html_icono_tren(id_linea: int) -> str:
    html = f'<div class="icono-tren" style="background:{COLORES[id_linea]}"><i class="material-icons">train</i></div>'
    return f"L.divIcon({{className: '', html: {json.dumps(html)}, iconSize: [22, 22], iconAnchor: [11, 11]}})"  #json.dumps??


def dibujar_red(mapa) -> dict:
    """Pinta las líneas y pone un icono por estación. Devuelve {nombre: marcador} para poder configurarlos luego."""
    ya_conexiones = set()  # para no dibujar dos veces el mismo tramo (A->B y B->A)
    for e in redmetro.estaciones.values():
        for c in e.conexiones:
            if not c.es_transbordo and (c.estacion_destino.id_nodo, e.id_nodo) not in ya_conexiones:
                mapa.generic_layer(name="polyline", args=[
                    [(e.latitud, e.longitud), (c.estacion_destino.latitud, c.estacion_destino.longitud)],
                    {"color": COLORES[e.id_linea], "weight": 10}])
                ya_conexiones.add((e.id_nodo, c.estacion_destino.id_nodo))

    # un marcador por estación (no por nodo), así las de transbordo no salen dos veces
    marcadores = {}
    for nombre, nodos in redmetro.estaciones_por_nombre.items():
        marcadores[nombre] = mapa.marker(latlng=(nodos[0].latitud, nodos[0].longitud))
    return marcadores


def configurar_marcadores(marcadores: dict):
    # Esto solo se puede hacer cuando el mapa ya está cargado en el navegador (si no, NiceGUI ignora las llamadas).
    # Los métodos con ':' delante reciben código JS en vez de valores normales
    for nombre, marcador in marcadores.items():
        marcador.run_method(":setIcon", html_icono(nombre))
        marcador.run_method("bindTooltip", nombre, {"direction": "top"})  # hover -> nombre
        marcador.run_method("bindPopup", f"<b>{nombre}</b>", {"minWidth": 310})  # el contenido de verdad se pone al hacer clic
        # al hacer clic quitamos el tooltip (si no se queda debajo del popup) y avisamos a Python
        # con un evento propio, que lo recoge ui.on('estacion_click', ...)
        marcador.run_method(":on", "'click'",
                            f"(e) => {{ e.target.closeTooltip(); emitEvent('estacion_click', {json.dumps(nombre)}); }}")


@ui.page("/")  # cada usuario que abre la página tiene sus propios controles y su propia ruta
async def pagina_principal():
    ui.add_css(CSS_ICONOS)
    ui.add_css(CSS_ITINERARIO)
    with ui.header().classes("items-center"):  # header fijo en la parte superior de la pantalla
        ui.label("Metrorrey · Planificador de rutas").classes("text-xl font-bold")
        ui.label("Planifica tu viaje en el metro de Monterrey").classes("text-sm text-gray-500")

    nombres = redmetro.nombres_estaciones()  # cada estación una sola vez (también las de transbordo)
    estado = {"capas_ruta": []}  # capas de la ruta dibujada, para poder borrarlas en la siguiente búsqueda

    with ui.row().classes("w-full no-wrap items-start"):
        # columna izquierda: formulario de búsqueda
        with ui.card().classes("w-96 shrink-0"):
            ui.label("Buscar ruta").classes("text-lg font-bold")
            origen = ui.select(nombres, label="Origen", with_input=True).classes("w-full")
            destino = ui.select(nombres, label="Destino", with_input=True).classes("w-full")
            ui.separator()
            ui.label("Opciones").classes("font-bold")
            ascensor = ui.checkbox("Solo estaciones con ascensor")
            hora = ui.input("Hora de salida (HH:MM)", value="08:00")
            ver_trenes = ui.switch("Ver trenes en el mapa", value=True)
            hora_mty = ui.switch("Usar hora de Monterrey", value=True)
            ui.button("Calcular ruta", on_click=lambda: calcular()).classes("w-full")
            resultado = ui.column().classes("w-full")

        # columna derecha: mapa
        mapa = ui.leaflet(
            center=(25.72, -100.305),  # latitud y longitud de Monterrey para que quede centrado
            zoom=13,
            options={
                "minZoom": 13,
                "maxZoom": 17,
                "maxBounds": [[25.60, -100.39], [25.82, -100.22]],  # que no se pueda mover a otra ciudad
                "maxBoundsViscosity": 1.0,
            },
        ).classes("grow").style("height: 85vh")
    marcadores = dibujar_red(mapa)
    
    with ui.dialog() as dialog_estacion, ui.card().classes("w-96"):
        titulo_estacion = ui.label("Estacion").classes("text-lg font-bold")
        ui.separator()
        ui.label("Próximos trenes").classes("text-blue-700 font-bold")
        lista_proximos_trenes = ui.column().classes("w-full gap-1")
        ui.separator()
        ui.label("Horarios programados").classes("text-blue-700 font-bold")
        lista_horarios_programados = ui.scroll_area().classes("w-full h-40 border rounded p-2")
        ui.button("Cerrar", on_click = dialog_estacion.close).classes("w-full q-mt-sm")

    def abrir_horario_estacion(nombre : str, momento : datetime):
        titulo_estacion.text = f"{nombre} · {momento: %H:%M}"
        segundos = segundos_del_dia(momento)
        lista_proximos_trenes.clear()
        with lista_proximos_trenes:
            proximos_trenes = simulacion.proximos_trenes(nombre, segundos)
            if not proximos_trenes:
                ui.label("No hay trenes próximamente").classes("text-sm text-gray-500")
            else:
                for linea, hacia, espera in proximos_trenes:
                    minutos = int(espera//60)
                    if minutos == 0:
                        texto_espera = "LLegando ahora"
                    else:
                        texto_espera = f"En {minutos} min"
                    ui.label(f"Tren de línea {linea} hacia {hacia}: {texto_espera}").classes("text-sm")
        lista_horarios_programados.clear()
        with lista_horarios_programados:
            for id_linea in redmetro.lineas_de(nombre):
                linea = redmetro.lineas[id_linea]
                ui.label(f"Linea {id_linea} ({linea.color})").classes("text-xs font-bold q-mt-xs")
                for tramo in linea.frecuencias:
                    minutos = tramo["segundos"]//60
                    ui.label(f"· {tramo["inicio"]} - {tramo["fin"]}: cada {minutos} min")
                for tramo_hora_punta in linea.frecuencias_hora_punta:
                    minutos_hora_punta = tramo_hora_punta["segundos"]//60
                    ui.label(f"· {tramo_hora_punta["inicio"]} - {tramo_hora_punta["fin"]}: cada {minutos_hora_punta} min")

        dialog_estacion.open()

    def estacion_pulsada(e):
        # e.args es el nombre que mandamos desde JS; calculamos el popup en ese momento para que la hora sea la actual
        nombre = e.args
        if nombre in marcadores:
            momento_actual = ahora(hora_mty.value)
            marcadores[nombre].run_method("setPopupContent", html_popup(nombre, momento_actual))
            abrir_horario_estacion(nombre, momento_actual)

    ui.on("estacion_click", estacion_pulsada)

    def calcular():
        resultado.clear()  # limpia el resultado anterior
        for capa in estado["capas_ruta"]:
            mapa.remove_layer(capa)  # borra la ruta dibujada anteriormente
        estado["capas_ruta"] = []

        if not origen.value or not destino.value:
            ui.notify("Elige origen y destino", type="warning"); return
        if origen.value == destino.value:
            ui.notify("Origen y destino son la misma estación", type="warning"); return
        try:
            minutos = modelos.hora_a_minutos(hora.value)
        except ValueError as error:
            ui.notify(str(error), type="warning"); return
        if not modelos.en_servicio(minutos):
            ui.notify("El metro no tiene servicio a esa hora (05:00 - 24:00)", type="warning"); return

        nivel = 1 if ascensor.value else 0  # TODO: confirmar qué significa cada nivel (0, 1, 2) del JSON
        buscador = algoritmo.Buscador_A_estrella(redmetro)
        res : algoritmo.Ruta = buscador.rutaOptima(origen.value, destino.value, minutos, nivel)
        if res is None:
            ui.notify("No existe ruta con esas condiciones (accesibilidad u horario de cierre)", type="negative"); return
        if minutos + res.tiempo_total_min > modelos.CIERRE_MIN:
            ui.notify("Ojo: llegarías después del cierre del metro (24:00)", type="warning")

        # La ruta en azul, gordita y con las puntas redondeadas. Debajo va otra línea blanca un poco más
        # ancha que hace de borde, para que se distinga bien encima de los colores de las líneas.
        # Las estaciones y los trenes son marcadores y Leaflet siempre los pinta por encima de las líneas,
        # así que la ruta no los tapa.
        puntos = [(e.latitud, e.longitud) for e in res.estaciones]
        redondo = {"lineCap": "round", "lineJoin": "round"}
        estado["capas_ruta"] = [
            mapa.generic_layer(name="polyline", args=[puntos, {"color": "white", "weight": 16, "opacity": 0.9, **redondo}]),
            mapa.generic_layer(name="polyline", args=[puntos, {"color": "#1a73e8", "weight": 10, "opacity": 1, **redondo}]),
        ]
        # encuadramos el mapa en la ruta, con un poco de margen
        lats, lons = [p[0] for p in puntos], [p[1] for p in puntos]
        mapa.run_map_method("fitBounds", [[min(lats), min(lons)], [max(lats), max(lons)]], {"padding": [60, 60]})

        with resultado:
            # sanitize=False porque el HTML lo generamos nosotros (y los nombres van escapados)
            ui.html(html_itinerario(res, partir_en_tramos(res, simulacion), COLORES), sanitize=False).classes("w-full")

    trenes_en_mapa = {}  # id del tren -> su marcador, para moverlo en vez de crearlo cada vez

    def actualizar_trenes():
        en_marcha = simulacion.trenes_en_marcha(segundos_del_dia(ahora(hora_mty.value))) if ver_trenes.value else []
        siguen = set()
        with mapa:  # hace falta para poder crear capas desde un timer
            for tren in en_marcha:
                siguen.add(tren.id_tren)
                if tren.id_tren in trenes_en_mapa:
                    trenes_en_mapa[tren.id_tren].move(tren.latitud, tren.longitud)
                else:
                    # el tren va por debajo de las estaciones: si no, cuando pasa por una tapa el icono y no se puede pinchar
                    m = mapa.marker(latlng=(tren.latitud, tren.longitud), options={"zIndexOffset": -1000})
                    m.run_method(":setIcon", html_icono_tren(tren.id_linea))
                    m.run_method("bindTooltip", f"Línea {tren.id_linea} hacia {tren.hacia}", {"direction": "top"})
                    trenes_en_mapa[tren.id_tren] = m
        # los que ya han llegado a la cabecera (o si se ha apagado el switch) se quitan
        for id_tren in list(trenes_en_mapa):
            if id_tren not in siguen:
                mapa.remove_layer(trenes_en_mapa.pop(id_tren))

    # esperamos a que el mapa esté listo en el navegador y entonces ponemos iconos, tooltips y clics
    await mapa.initialized()
    configurar_marcadores(marcadores)
    actualizar_trenes()
    ui.timer(1.0, actualizar_trenes)  # cada segundo recolocamos los trenes
    hora_mty.on_value_change(lambda: actualizar_trenes())


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(title="Metrorrey")  # arranca la app con el título Metrorrey en la pestaña del navegador
