import json
from datetime import datetime
from html import escape
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from nicegui import app, ui

import algoritmo
import modelos
from trenes import SimulacionTrenes
from itinerario import CSS_ITINERARIO, partir_en_tramos, html_itinerario

# Carpeta con el logo y el favicon de RutaMTY. La servimos en la web como /marca/...
CARPETA_MARCA = Path(__file__).parent / "marca"
app.add_static_files("/marca", CARPETA_MARCA)

# La red se carga una sola vez y no se modifica, así que se puede compartir entre todos los usuarios
redmetro = modelos.RedMetro(Path(__file__).parent / "datos.json")
simulacion = SimulacionTrenes(redmetro)

#TODO: 
    #los trenes que se muestran sobre el mapa, en qué momento están?

COLORES = {l.id_linea : l.color for l in redmetro.lineas.values()}

# Colores de la marca RutaMTY (ver guía de marca)
AZUL_NOCHE = "#0F2A4A"   # principal: cabecera, títulos
AZUL_RUTA = "#1A73E8"    # secundario: botones y la ruta en el mapa
NIEBLA = "#F5F7FA"       # fondo de la página

CSS_MARCA = f"""
body {{ background-color: {NIEBLA}; }}
.titulo-marca {{ font-size: 22px; font-weight: 800; letter-spacing: -0.5px; line-height: 1; }}
.titulo-marca span {{ color: #5AA2FF; }}
.logo-cabecera {{ width: 38px; height: 38px; border-radius: 9px; box-shadow: 0 0 0 1px #2a4b75; }}
.tarjeta {{ border-radius: 14px; }}
.tarjeta .titulo {{ color: {AZUL_NOCHE}; }}
/* botones de la ventanita de cada estación */
.botones-popup {{ display: flex; gap: 8px; margin-top: 10px; }}
.botones-popup button {{
    flex: 1; padding: 7px 0; border-radius: 8px; font-weight: 600; font-size: 13px; cursor: pointer;
    border: 1.5px solid {AZUL_RUTA}; background: white; color: {AZUL_RUTA};
}}
.botones-popup button.lleno {{ background: {AZUL_RUTA}; color: white; }}
.botones-popup button:hover {{ filter: brightness(0.95); }}
/* "Mostrar en el mapa": el mapa lleva la clase ocultar-metro u ocultar-bus y se esconde lo de ese tipo.
   Las estaciones mixtas (metro + bus) no llevan ninguna de las dos clases, así que se ven siempre */
.ocultar-metro .linea-metro, .ocultar-metro .est-metro,
.ocultar-bus .linea-bus, .ocultar-bus .est-bus {{ display: none; }}
/* en el móvil el formulario va arriba y el mapa debajo, a todo el ancho */
.mapa-red {{ height: 85vh; }}
@media (max-width: 767px) {{
    .contenido {{ flex-direction: column; flex-wrap: wrap !important; }}
    .contenido > .tarjeta {{ width: 100% !important; }}
    .mapa-red {{ width: 100%; height: 60vh; }}
    .subtitulo-marca {{ display: none; }}
}}
"""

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


#TODO: distinguir entre iconos de tren y de bus. Crear icono de bus
def html_icono_estacion(nombre: str) -> str:
    lineas = redmetro.lineas_de(nombre)
    colores = [redmetro.lineas[l].color for l in lineas]
    solo_bus = all(redmetro.lineas[l].es_bus for l in lineas)
    solo_metro = not any(redmetro.lineas[l].es_bus for l in lineas)
    icono = "directions_bus" if solo_bus else "subway"
    # clase para poder ocultarla desde "Mostrar en el mapa" (est-mixta = pasan metro y bus)
    tipo = "est-bus" if solo_bus else ("est-metro" if solo_metro else "est-mixta")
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
    html = f'<div class="{clase}" style="{estilo}"><i class="material-icons">{icono}</i></div>'
    # className con nuestra clase (así además se quita el cuadrado blanco que Leaflet pone por defecto);
    # los anchor centran el icono en la estación
    return (f"L.divIcon({{className: '{tipo}', html: {json.dumps(html)}, iconSize: [{tam}, {tam}], "
            f"iconAnchor: [{tam // 2}, {tam // 2}], popupAnchor: [0, -{tam // 2}], tooltipAnchor: [0, -{tam // 2}]}})")

TEXTO_ACCESIBILIDAD = {
    2: "Ascensor y escaleras mecánicas",
    1: "Escaleras mecánicas (sin ascensor)",
    0: "Solo escaleras fijas",
}

def info_accesibilidad(nombre: str) -> str:
    nodos = redmetro.estaciones_por_nombre.get(nombre, [])
    metro = [e for e in nodos if not redmetro.lineas[e.id_linea].es_bus]
    tiene_bus = any(redmetro.lineas[e.id_linea].es_bus for e in nodos)
    if not metro:
        return "Parada de bus a nivel de calle (accesible)"
    nivel = metro[0].nivel_accesibilidad
    texto = f"Metro: {TEXTO_ACCESIBILIDAD[nivel]}"
    if tiene_bus and nivel < 2:
        texto += " · Bus accesible a nivel de calle"
    return texto

def html_popup(nombre: str, momento: datetime) -> str:
    segundos = segundos_del_dia(momento)
    filas = ""
    for id_linea, hacia, espera in simulacion.proximos_trenes(nombre, segundos):
        if espera is None:
            texto = "sin más salidas hoy" if segundos >= modelos.APERTURA_MIN * 60 else "abre a las 05:00"
        else:
            minutos = int(espera // 60)
            texto = "<b>llegando</b>" if minutos == 0 else f"<b>{minutos} min</b>"
        prefijo = "B" if redmetro.lineas[id_linea].es_bus else "L"
        filas += (f'<div style="margin-top:4px; display:flex; justify-content:space-between; gap:12px">'
                  f'<span><span style="background:{redmetro.lineas[id_linea].color};color:{"#1F2933" if id_linea == 1 else "white"};border-radius:4px;'
                  f'padding:0 5px;font-weight:bold">{prefijo}{id_linea}</span> → {hacia}</span><span>{texto}</span></div>')
    acc = info_accesibilidad(nombre)
    # Botones para usar la estación como origen o destino sin ir al desplegable (estilo en CSS_MARCA).
    # json.dumps convierte el nombre en un texto de JavaScript con sus comillas ("Cuauhtémoc"), y escape cambia
    # esas comillas por &quot; para que no corten el onclick="...".
    nombre_js = escape(json.dumps(nombre))
    botones = (f'<div class="botones-popup">'
               f'<button onclick="emitEvent(\'elegir_origen\', {nombre_js})">Salir de aquí</button>'
               f'<button class="lleno" onclick="emitEvent(\'elegir_destino\', {nombre_js})">Ir aquí</button></div>')
    return (f'<div style="font-size:14px"><b>{escape(nombre)}</b>'
            f'<div style="color:#555;font-size:12px;margin:2px 0 6px">{acc}</div>{filas}'
            f'<div style="color:gray;font-size:11px;margin-top:6px">Aprox. · son las {momento:%H:%M}</div>{botones}</div>')


def html_icono_tren(id_linea: int) -> str:
    icono = "directions_bus" if redmetro.lineas[id_linea].es_bus else "train"
    html = f'<div class="icono-tren" style="background:{redmetro.lineas[id_linea].color}"><i class="material-icons">{icono}</i></div>'
    return f"L.divIcon({{className: '', html: {json.dumps(html)}, iconSize: [22, 22], iconAnchor: [11, 11]}})"

def dibujar_red(mapa) -> dict:
    ya_conexiones = set()  # para no dibujar dos veces el mismo tramo (A->B y B->A)
    for e in redmetro.estaciones.values():
        for c in e.conexiones:
            if not c.es_transbordo and (c.estacion_destino.id_nodo, e.id_nodo) not in ya_conexiones:
                if redmetro.lineas[e.id_linea].es_bus:
                    mapa.generic_layer(name="polyline", args=[
                                            [(e.latitud, e.longitud), (c.estacion_destino.latitud, c.estacion_destino.longitud)],
                                            {"color": "white", "weight": 7, "opacity": 0.9, "className": "linea-bus"}])
                    mapa.generic_layer(name="polyline", args=[
                        [(e.latitud, e.longitud), (c.estacion_destino.latitud, c.estacion_destino.longitud)],
                        {"color": redmetro.lineas[e.id_linea].color, "weight": 5, "dashArray": "1%, 1%",
                         "className": "linea-bus"}])
                else:
                    mapa.generic_layer(name="polyline", args=[
                        [(e.latitud, e.longitud), (c.estacion_destino.latitud, c.estacion_destino.longitud)],
                        {"color": redmetro.lineas[e.id_linea].color, "weight": 10, "className": "linea-metro"}])
                ya_conexiones.add((e.id_nodo, c.estacion_destino.id_nodo))

    # un marcador por estación (no por nodo), así las de transbordo no salen dos veces
    marcadores = {}
    for nombre, nodos in redmetro.estaciones_por_nombre.items():
        marcadores[nombre] = mapa.marker(latlng=(nodos[0].latitud, nodos[0].longitud))
    return marcadores


def configurar_marcadores(marcadores: dict):
    # Esto solo se puede hacer cuando el mapa ya está cargado en el navegador (si no, NiceGUI ignora las llamadas).
    for nombre, marcador in marcadores.items():
        marcador.run_method(":setIcon", html_icono_estacion(nombre))
        marcador.run_method("bindTooltip", nombre, {"direction": "top"})  # hover -> nombre
        marcador.run_method("bindPopup", f"<b>{nombre}</b>", {"minWidth": 310})  # el contenido de verdad se pone al hacer clic
        marcador.run_method(":on", "'click'",
                            f"(e) => {{ e.target.closeTooltip(); emitEvent('estacion_click', {json.dumps(nombre)}); }}")


@ui.page("/")  # cada usuario que abre la página tiene sus propios controles y su propia ruta
async def pagina_principal():
    #Construcción de la página
    ui.add_css(CSS_MARCA)
    ui.add_css(CSS_ICONOS)
    ui.add_css(CSS_ITINERARIO)
    # colores de la marca: NiceGUI los usa en botones, interruptores, casillas, avisos...
    ui.colors(primary=AZUL_RUTA, secondary=AZUL_NOCHE, positive="#2E9E44", negative="#D62828", warning="#F2C200")
    # cabecera: logo + nombre de la app sobre el azul noche
    with ui.header().classes("items-center gap-3 px-5 py-2").style(f"background-color: {AZUL_NOCHE}"):
        ui.image("/marca/logo-icono.svg").classes("logo-cabecera")
        ui.html('<div class="titulo-marca">Ruta<span>MTY</span></div>', sanitize=False)
        ui.label("Tu ruta en el metro de Monterrey").classes("subtitulo-marca text-sm").style("color: #B7C6DA")

    nombres = redmetro.nombres_estaciones()
    estado = {"capas_ruta": []} #por qué es un diccionario y no una lista directamente???

    with ui.row().classes("contenido w-full no-wrap items-start"):
        # columna izquierda: formulario de búsqueda
        with ui.card().classes("tarjeta w-96 shrink-0"):
            ui.label("¿A dónde vas?").classes("titulo text-lg font-bold")
            origen = ui.select(nombres, label="Origen", with_input=True).classes("w-full")
            destino = ui.select(nombres, label="Destino", with_input=True).classes("w-full")
            ui.separator()
            ui.label("Opciones").classes("font-bold")
            ascensor = ui.checkbox("Solo estaciones con ascensor")
            escaleras_mecanicas = ui.checkbox("Solo estaciones con escaleras mecánicas")
            #escaleras_mecanicas.bind_value_from(target_object=ascensor, target_name="value") de momento la quito
            hora = ui.input("Hora de salida (HH:MM)", value="08:00")
            # qué se ve en el mapa: solo metro, solo bus o todo; y dentro, si se ven los vehículos moviéndose
            ui.label("Mostrar en el mapa").classes("font-bold mt-2")
            capas = ui.toggle({"metro": "Metro", "bus": "Bus", "todo": "Todo"}, value="todo") \
                .props("spread no-caps unelevated rounded toggle-color=primary").classes("w-full")
            ver_trenes = ui.checkbox("Trenes en movimiento", value=True) \
                .bind_visibility_from(capas, "value", lambda v: v in ("metro", "todo"))
            ver_buses = ui.checkbox("Buses en movimiento", value=True) \
                .bind_visibility_from(capas, "value", lambda v: v in ("bus", "todo"))
            hora_mty = ui.switch("Usar hora de Monterrey", value=True)
            ui.button("Calcular ruta", icon="directions", on_click=lambda: calcular()).classes("w-full").props("unelevated rounded")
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
        ).classes("mapa-red grow tarjeta")
    marcadores = dibujar_red(mapa)

    def estacion_pulsada(e):
        nombre = e.args
        if nombre in marcadores:
            marcadores[nombre].run_method("setPopupContent", html_popup(nombre, ahora(hora_mty.value)))

    #respondemos a los eventos custom que lanzamos al pulsar en las estaciones y botones 
    ui.on("estacion_click", estacion_pulsada)
    def elegir_desde_mapa(campo, nombre: str):
        # pone la estación en el desplegable (origen o destino) y cierra su ventanita para despejar el mapa
        campo.set_value(nombre)
        marcadores[nombre].run_method("closePopup")

    ui.on("elegir_origen", lambda e: elegir_desde_mapa(origen, e.args))
    ui.on("elegir_destino", lambda e: elegir_desde_mapa(destino, e.args))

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
            mapa.generic_layer(name="polyline", args=[puntos, {"color": AZUL_RUTA, "weight": 10, "opacity": 1, **redondo}]),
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
        def se_ve(tren) -> bool:
            if redmetro.lineas[tren.id_linea].es_bus:
                return capas.value in ("bus", "todo") and ver_buses.value
            return capas.value in ("metro", "todo") and ver_trenes.value
        en_marcha = [t for t in simulacion.trenes_en_marcha(segundos_del_dia(ahora(hora_mty.value))) if se_ve(t)]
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
                    tipo = "Bus" if redmetro.lineas[tren.id_linea].es_bus else "Línea"
                    m.run_method("bindTooltip", f"{tipo} {tren.id_linea} hacia {tren.hacia}", {"direction": "top"})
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

    def cambiar_capas():
        # pone al mapa la clase que oculta lo que no se quiere ver (ver CSS_MARCA) y recoloca los vehículos
        mapa.classes(remove="ocultar-metro ocultar-bus")
        if capas.value == "metro":
            mapa.classes(add="ocultar-bus")
        elif capas.value == "bus":
            mapa.classes(add="ocultar-metro")
        actualizar_trenes()

    for control in (capas, ver_trenes, ver_buses):
        control.on_value_change(lambda: cambiar_capas())


if __name__ in {"__main__", "__mp_main__"}:
    # título e icono de la pestaña del navegador
    ui.run(title="RutaMTY · Tu ruta en el metro de Monterrey", favicon=CARPETA_MARCA / "favicon.svg")
