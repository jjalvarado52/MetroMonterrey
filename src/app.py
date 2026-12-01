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
simulacion = SimulacionTrenes(redmetro)

#TODO: 
    #los trenes que se muestran sobre el mapa, en qué momento están?

COLORES = {l.id_linea : l.color for l in redmetro.lineas.values()}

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
.boton_del_popup_elegir_estacion{
    width:100%; margin-top:6px; padding:7px 10px; border:1px solid #d1d5db; 
            border-radius:6px; background:white; color:#374151; cursor:pointer; font-weight:600; 
}
.boton_del_popup_elegir_estacion:active { 
     background-color: gray;
}
.icono-tren i { font-size: 14px; color: white; }
.icono-bus {
    width: 100%; height: 100%; box-sizing: border-box; border-radius: 10px; border: 2px solid lightblue;
    display: flex; align-items: center; justify-content: center; box-shadow: 0 1px 4px rgba(0,0,0,.6);
}
.icono-bus i { font-size: 14px; color: lightgray; }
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


def html_icono_estacion(nombre: str) -> str:
    colores = [redmetro.lineas[l].color for l in redmetro.lineas_de(nombre)]
    if len(colores) == 1:
        clase, tam = "icono-estacion", 22
        estilo = f"border-color: {colores[0]};"
    else:
        # estación de transbordo: un poco más grande y el borde mitad de un color, mitad del otro
        clase, tam = "icono-estacion transbordo", 28
        paso = 100 / len(colores)
        sectores = ", ".join(f"{c} {i * paso:.1f}% {(i + 1) * paso:.1f}%" for i, c in enumerate(colores))
        estilo = (f"border-color: transparent; background: linear-gradient(white, white) padding-box, "
                  f"conic-gradient({sectores}) border-box;")
    html = f'<div class="{clase}" style="{estilo}"><i class="material-icons">subway</i></div>'
    # className vacío para quitar el cuadrado blanco que Leaflet pone por defecto; los anchor centran el icono en la estación
    return (f"L.divIcon({{className: '', html: {json.dumps(html)}, iconSize: [{tam}, {tam}], "
            f"iconAnchor: [{tam // 2}, {tam // 2}], popupAnchor: [0, -{tam // 2}], tooltipAnchor: [0, -{tam // 2}]}})")


def html_popup(nombre: str, momento: datetime) -> str:
    segundos = segundos_del_dia(momento)
    filas = ""
    for id_linea, hacia, espera in simulacion.proximos_trenes(nombre, segundos):
        if espera is None:
            texto = "sin más trenes hoy" if segundos >= modelos.APERTURA_MIN * 60 else "abre a las 05:00"
        else:
            minutos = int(espera // 60)
            texto = "<b>llegando</b>" if minutos == 0 else f"<b>{minutos} min</b>"
        filas += (f'<div style="margin-top:4px; display:flex; justify-content:space-between; gap:12px">'
                  f'<span><span style="background:{redmetro.lineas[id_linea].color};color:white;border-radius:4px;'
                  f'padding:0 5px;font-weight:bold">L{id_linea}</span> → {hacia}</span><span>{texto}</span></div>')
    filas += f"<div><button class='boton_del_popup_elegir_estacion' onclick=\"emitEvent('elegir_origen', '{nombre}')\">Elegir origen</button></div>"
    filas += f"<div><button class='boton_del_popup_elegir_estacion' onclick=\"emitEvent('elegir_destino', '{nombre}')\">Elegir destino</button></div>"
    return (f'<div style="font-size:14px"><b>{nombre}</b>{filas}'   #me parece que aquí va un json.dumps, pero me daba error el dumps y asi, no
            f'<div style="color:gray;font-size:11px;margin-top:6px">Aprox. · son las {momento:%H:%M}</div></div>')



def html_icono_bus(color: str) -> str:
    html = f'<div class="icono-bus" style="background:{color}"><i class="material-icons">directions_bus</i></div>'
    return f"L.divIcon({{className: '', html: {json.dumps(html)}, iconSize: [22, 22], iconAnchor: [11, 11]}})"

def html_icono_tren(id_linea: int) -> str:
    html = f'<div class="icono-tren" style="background:{redmetro.lineas[id_linea].color}"><i class="material-icons">train</i></div>'
    return f"L.divIcon({{className: '', html: {json.dumps(html)}, iconSize: [22, 22], iconAnchor: [11, 11]}})"


def dibujar_red(mapa) -> dict:
    ya_conexiones = set()  # para no dibujar dos veces el mismo tramo (A->B y B->A)
    for e in redmetro.estaciones.values():
        for c in e.conexiones:
            if not c.es_transbordo and (c.estacion_destino.id_nodo, e.id_nodo) not in ya_conexiones:
                if(e.id_linea > 3):
                    mapa.generic_layer(name="polyline", args=[
                                            [(e.latitud, e.longitud), (c.estacion_destino.latitud, c.estacion_destino.longitud)],
                                            {"color": "white", "weight": 5, "opacity": 0.9}])
                    mapa.generic_layer(name="polyline", args=[
                        [(e.latitud, e.longitud), (c.estacion_destino.latitud, c.estacion_destino.longitud)],
                        {"color": redmetro.lineas[e.id_linea].color, "weight": 3, "dashArray": "1%, 1%"}])
                else:
                    mapa.generic_layer(name="polyline", args=[
                        [(e.latitud, e.longitud), (c.estacion_destino.latitud, c.estacion_destino.longitud)],
                        {"color": redmetro.lineas[e.id_linea].color, "weight": 10}])
                ya_conexiones.add((e.id_nodo, c.estacion_destino.id_nodo))

    # un marcador por estación (no por nodo), así las de transbordo no salen dos veces
    marcadores = {}
    for nombre, nodos in redmetro.estaciones_por_nombre.items():
        marcadores[nombre] = {'marker' : mapa.marker(latlng=(nodos[0].latitud, nodos[0].longitud)), 'tipo' : "estacion" if nodos[0].id_linea <= 3 else "bus"}
    return marcadores


def configurar_marcadores(marcadores: dict):
    # Esto solo se puede hacer cuando el mapa ya está cargado en el navegador (si no, NiceGUI ignora las llamadas).
    for nombre, dict_marcador in marcadores.items():
        marcador = dict_marcador['marker']
        if redmetro.estaciones_por_nombre[nombre][0].id_linea > 3:
            marcador.run_method(":setIcon", html_icono_bus(redmetro.lineas[redmetro.estaciones_por_nombre[nombre][0].id_linea].color))
        else:
            marcador.run_method(":setIcon", html_icono_estacion(nombre))
        marcador.run_method("bindTooltip", nombre, {"direction": "top"})  # hover -> nombre
        marcador.run_method("bindPopup", f"<b>{nombre}</b>", {"minWidth": 310})  # el contenido de verdad se pone al hacer clic
        marcador.run_method(":on", "'click'",
                            f"(e) => {{ e.target.closeTooltip(); emitEvent('estacion_click', {json.dumps(nombre)}); }}")


@ui.page("/")  # cada usuario que abre la página tiene sus propios controles y su propia ruta
async def pagina_principal():
    #Construcción de la página
    ui.add_css(CSS_ICONOS)
    ui.add_css(CSS_ITINERARIO)
    with ui.header().classes("items-center"):
        ui.label("Metrorrey · Planificador de rutas").classes("text-xl font-bold")
        ui.label("Planifica tu viaje en el metro de Monterrey").classes("text-sm text-gray-500")

    nombres = redmetro.nombres_estaciones()
    estado = {"capas_ruta": []} #por qué es un diccionario y no una lista directamente???

    with ui.row().classes("w-full no-wrap items-start"):
        # columna izquierda: formulario de búsqueda
        with ui.card().classes("w-96 shrink-0"):
            ui.label("Buscar ruta").classes("text-lg font-bold")
            origen = ui.select(nombres, label="Origen", with_input=True).classes("w-full")
            destino = ui.select(nombres, label="Destino", with_input=True).classes("w-full")
            ui.separator()
            ui.label("Opciones").classes("font-bold")
            ascensor = ui.checkbox("Solo estaciones con ascensor")
            escaleras_mecanicas = ui.checkbox("Solo estaciones con escaleras mecánicas")
            #escaleras_mecanicas.bind_value_from(target_object=ascensor, target_name="value") de momento la quito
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
                "maxBounds": [[25.60, -100.39], [25.82, -100.22]],  # limitamos el movimiento del mapa a Monterrey
                "maxBoundsViscosity": 1.0,
            },
        ).classes("grow").style("height: 85vh")
    marcadores = dibujar_red(mapa)

    def estacion_pulsada(e):
        nombre = e.args
        if nombre in marcadores:
            marcadores[nombre]['marker'].run_method("setPopupContent", html_popup(nombre, ahora(hora_mty.value)))

    #respondemos a los eventos custom que lanzamos al pulsar en las estaciones y botones 
    ui.on("estacion_click", estacion_pulsada)
    ui.on("elegir_origen", lambda e: origen.set_value(e.args))
    ui.on("elegir_destino", lambda e: destino.set_value(e.args))

    def calcular():
        #lo movería arriba para no crear varios buscadores para una misma página?? acaso tiene sentido?? acaso tiene sentido sacarlo del entorno asíncrono??
        buscador = algoritmo.Buscador_A_estrella(redmetro, simulacion)
        #calcula y muestra la ruta 
        resultado.clear()  # limpia el resultado anterior
        for capa in estado["capas_ruta"]:
            mapa.remove_layer(capa)  # borra la ruta dibujada anteriormente
        estado["capas_ruta"] = []

        #lanzamos errores si es necesario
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

        #establecemos el nivel de accesibilidad
        # NOTA: nivel 0 es accesibilidad nula, nivel 1 es escaleras mecánicas y nivel 2 es ascensor (+ escaleras)
        if ascensor.value:
            nivel = 2
        elif escaleras_mecanicas.value:
            nivel = 1
        else:
            nivel = 0
        
        try:
            res: algoritmo.Ruta = buscador.rutaOptima(origen.value, destino.value, minutos, nivel)
        except ValueError as error:
            # rutaOptima lanza ValueError con un mensaje claro si la estación no es accesible
            # o si a esa hora no hay servicio; se lo enseñamos tal cual al usuario
            ui.notify(str(error), type="negative"); return
        except Exception as error:
            # cualquier otro fallo es un bug del algoritmo: lo avisamos en vez de que la app se quede colgada
            # y lo sacamos por la terminal para poder depurarlo
            print("Error en el algoritmo:", repr(error))
            ui.notify(f"Error en el algoritmo: {error!r}", type="negative", multi_line=True); return
        # cuando no hay camino, rutaOptima devuelve una Ruta sin estaciones y con tiempo -1
        if not res.estaciones or res.tiempo_total_seg < 0:
            ui.notify("No existe ruta con esas condiciones", type="negative"); return
        if minutos + res.tiempo_total_min > modelos.CIERRE_MIN:
            ui.notify("Ojo: llegarías después del cierre del metro (24:00)", type="warning")

        #pintamos la ruta sobre el mapa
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
            tramos = partir_en_tramos(res, simulacion)
            ui.html(html_itinerario(res, tramos, COLORES), sanitize=False).classes("w-full")

    trenes_en_mapa = {}  # id del tren -> su marcador, para moverlo en vez de crearlo cada vez

    def actualizar_trenes():
        """Se llama cada segundo: crea los trenes que acaban de salir, mueve los que van circulando
        y quita los que han llegado al final de la línea."""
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
                    m.run_method(":setIcon", html_icono_tren(tren.id_linea) if tren.id_linea <= 3 else html_icono_bus(redmetro.lineas[tren.id_linea].color))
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
