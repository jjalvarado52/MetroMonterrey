from pathlib import Path
from nicegui import ui
from src import servicio
from datetime import datetime, timedelta

import src.algoritmo as algoritmo
import src.modelos as modelos

redmetro = modelos.RedMetro(Path(__file__).parent / "datos.json")
with ui.header().classes("items-center"): # creamos un header para que quede fijo en la parte superior de la pantalla
    ui.label("Metrorrey · Planificador de rutas").classes("text-xl font-bold")#creamos un con el nombre de la app y le damos un tamaño de letra grande y negrita
    ui.label("Planifica tu viaje en el metro de Monterrey").classes("text-sm text-gray-500") #creamos un subtitulo con un tamaño de letra pequeño y color gris
with ui.row().classes("w-full no-wrap items-start"):
    # columna izquierda: formulario de búsqueda
    with ui.card().classes("w-96 shrink-0"): #crea una caja para el formulario de búsqueda y le da un ancho fijo y que no se encoja
        ui.label("Buscar ruta").classes("text-lg font-bold")
        origen = ui.select({idx: val.nombre for idx, val in redmetro.estaciones.items()}, label="Origen", with_input=True).classes("w-full")
        destino = ui.select({idx: val.nombre for idx, val in redmetro.estaciones.items()}, label="Destino", with_input=True).classes("w-full")
        ui.separator()
        ui.label("Opciones").classes("font-bold")
        ascensor = ui.checkbox("Solo estaciones con ascensor")
        hora = ui.input("Hora de salida", value="08:00")
        ui.button("Calcular ruta", on_click=lambda:  calcular()).classes("w-full")
        resultado = ui.column().classes("w-full")
        ui.separator()
        ui.label("Consultar estaciones").classes("text-lg font-bold")
        select_estacion_info = ui.select(servicio.nombres_estaciones(), label="Elige estación", with_input=True).classes("w-full")
        ui.button("Ver próximos trenes", on_click=lambda: consultar_estaciones()).classes("w-full")
    # Columna derecha: mapa

    mapa = ui.leaflet(
        center=(25.72, -100.305), #latitud y longitud de Monterrey para que quede centrado
        zoom=13, # lo cerca que se ve el mapa al empezar
        options={
            "minZoom": 13, # no te puedes alejar mas de 13
            "maxZoom": 17, #max zoom de 17
            "maxBounds": [[25.60, -100.39], [25.82, -100.22]],  #limites del mapa para que no se pueda mover a otra ciudad
            "maxBoundsViscosity": 1.0, # los límites son estrictos, no se puede salir del mapa
        },
    ).classes("grow").style("height: 85vh") # le damos una altura para que se vea bien en la pantalla y que crezca con la ventana del navegador


ui.run(title="Metrorrey") #arranca la app con el titulo Metrorrey con un título en la pestaña del navegador

with ui.dialog() as dialog_estacion, ui.card().classes("w-96"):
    nombre_estacion = ui.label("Estación").classes("text-lg font-bold")
    ui.separator()

    ui.label("Tiempo real:").classes("font-bold text-blue-600")
    proximos_trenes = ui.column().classes("w-full q-my-sm")
    ui.separator()

    ui.label("Horario programado:").classes("font-bold text-gray-700")
    horario_programado = ui.scroll_area().classes("w-full q-my-sm")

    ui.button("Cerrar", on_click=dialog_estacion.close).classes("w-full")

def mostrar_info_estacion(estacion: str):
    e = servicio.ESTACIONES[estacion]
    titulo_estacion = f"Estación: {estacion}"

    hora_actual = datetime.now()
    proximos_trenes.clear()

    with proximos_trenes:
        minutos_proximos = [3, 6, 9]  # Simulación de tiempos de llegada de trenes
        for minutos in minutos_proximos:
            hora_llegada = (hora_actual + timedelta(minutes=minutos)).strftime("%H:%M")
            ui.label(f"Tren llegando en {minutos} min (aprox. {hora_llegada})").classes("text-sm")

    horario_programado.clear()
    with horario_programado:
        ui.label("Líneas que pasan por aquí: " + ", ".join(map(str, e["lineas"]))).classes("text-xs font-bold")
        ui.label("• 05:00 - Inicio de servicio").classes("text-xs")
        ui.label("• 06:00 a 09:30 - Frecuencia alta (cada 5 min)").classes("text-xs")
        ui.label("• 10:00 a 14:30 - Frecuencia normal (cada 15 min)").classes("text-xs")
        ui.label("• 17:00 a 21:00 - Hora punta (cada 5 min)").classes("text-xs")
        ui.label("• 24:00 - Cierre de servicio").classes("text-xs")

    dialog_estacion.open()

def consultar_estaciones():
    if not select_estacion_info.value:
        ui.notify("Seleccione una estación", type="warning")
        return
    mostrar_info_estacion(select_estacion_info.value)

def dibujar_red():
    ya = set()# ya = ya dibujadas para no dibujar dos veces la misma conexión (set() es un conjunto vacío)
    for nombre, e in servicio.ESTACIONES.items(): #recorremos todas las estaciones para dibujar la red de metro en el mapa
        for vecina in e["conexion"]: # para cada estación, recorremos sus conexiones y dibujamos una línea entre ellas
            par = frozenset((nombre, vecina)) # frozenset lo usamos para que el orden de los elementos no importe, así no dibujamos dos veces la misma conexión
            if par in ya:
                continue
            ya.add(par)
            v = servicio.ESTACIONES[vecina] # obtenemos la información de la estación vecina
            linea = (set(e["lineas"]) & set(v["lineas"]) or {e["lineas"][0]}).pop() # obtenemos la línea en común o la primera línea en caso de error
            mapa.generic_layer(name="polyline", args=[
                [(e["latitud"], e["longitud"]), (v["latitud"], v["longitud"])],
                {"color": servicio.COLORES[linea], "weight": 10}]) #adaptamos en el mapa el color de la línea según la línea de metro y le damos un grosor de 10
            
    for nombre, e in servicio.ESTACIONES.items():  # dibujamos un círculo en cada estación, más grande si es transbordo
        chincheta = mapa.generic_layer(name="circleMarker", args=[
            (e["latitud"], e["longitud"]),
            {"radius": 7 if len(e["lineas"]) > 1 else 5,  # transbordos más grandes
             "color": "black", "fillColor": "white", "fillOpacity": 1, "weight": 2}])

   
dibujar_red()


    #def calcular_ruta()

                         

capa_ruta = None #null


def calcular():
    redmetro.set_hora_salida(hora.value) #actualiza la hora de salida en el objeto redmetro con la hora que el usuario ha introducido en el formulario
    global capa_ruta #convierte la variable capa_ruta en global para poder modificarla dentro de la función
    ui.notify(f" {origen.value}  to {destino.value}", type="warning"); 
    if origen.value == None or not destino.value:
        ui.notify("Elige origen y destino", type="warning"); return #despliega un mensaje de advertencia si no se elige origen o destino
    if origen.value == destino.value:
        ui.notify("Origen y destino son la misma estación", type="warning"); return #despliega un mensaje de advertencia si origen y destino son la misma estación
    buscador = algoritmo.Buscador_A_estrella(redmetro) #crea un objeto de la clase Buscador_A_estrella con la red de metro cargada desde el archivo JSON
    res = buscador.algoritmo(origen.value, destino.value, ascensor.value) #le pedimos al servicio que nos calcule la ruta con los parámetros que le pasamos (origen, destino, y ascensor)
    resultado.clear() # limpia el resultado anterior para que no se acumulen los resultados de varias búsquedas
    if capa_ruta:
        mapa.remove_layer(capa_ruta) # si habia ua ruta dibujada anteriormente, la borramos para que no se acumulen
    if res is None:
        ui.notify("No existe ruta con esas condiciones", type="negative"); return # otro warning

    puntos = []
    print(f"Ruta: {res}")
    for n in res:
        e = redmetro.obtener_estacion(n)
        puntos.append((e.latitud, e.longitud)) #listado de puntos que forman la ruta, para dibujarla en el mapa (append es como arraylist.add)

    capa_ruta = mapa.generic_layer(name="polyline", args=[puntos, {"color": "#1E2123", "weight": 9, "opacity": 0.8}]) #dibuja una linea azul que pasa por los puntos de la ruta
    with resultado:
        ui.label(f"⏱ {res.tiempo_total_min:.0f} min · {len(res.transbordos)} transbordo(s)").classes("font-bold") #formato del resultado de la ruta 
        with ui.timeline(side="right"):
            for n in res.estaciones:
                ui.timeline_entry(title=n)

