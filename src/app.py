from nicegui import ui
from src import servicio

with ui.header().classes("items-center"): # creamos un header para que quede fijo en la parte superior de la pantalla
    ui.label("Metrorrey · Planificador de rutas").classes("text-xl font-bold")#creamos un con el nombre de la app y le damos un tamaño de letra grande y negrita

with ui.row().classes("w-full no-wrap items-start"):
    # columna izquierda: formulario de búsqueda
    with ui.card().classes("w-96 shrink-0"): #crea una caja para el formulario de búsqueda y le da un ancho fijo y que no se encoja
        ui.label("Buscar ruta").classes("text-lg font-bold")
        origen = ui.select(servicio.nombres_estaciones(), label="Origen", with_input=True).classes("w-full")
        destino = ui.select(servicio.nombres_estaciones(), label="Destino", with_input=True).classes("w-full")
        ui.separator()
        ui.label("Opciones").classes("font-bold")
        ascensor = ui.checkbox("Solo estaciones con ascensor")
        hora = ui.input("Hora de salida", value="08:00")
        ui.button("Calcular ruta", on_click=lambda: calcular()).classes("w-full") #calcula la ruta cuando se hace click en el botón y llama a la función calcular
        resultado = ui.column().classes("w-full")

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
    for e in servicio.ESTACIONES.values():  # dibujamos un círculo en cada estación, más grande si es transbordo
        mapa.generic_layer(name="circleMarker", args=[
            (e["latitud"], e["longitud"]),
            {"radius": 7 if len(e["lineas"]) > 1 else 5,  # transbordos más grandes
             "color": "black", "fillColor": "white", "fillOpacity": 1, "weight": 2}])

dibujar_red()


    #def calcular_ruta()

                         

capa_ruta = None #null

def calcular():
    global capa_ruta #convierte la variable capa_ruta en global para poder modificarla dentro de la función
    if not origen.value or not destino.value:
        ui.notify("Elige origen y destino", type="warning"); return #despliega un mensaje de advertencia si no se elige origen o destino
    if origen.value == destino.value:
        ui.notify("Origen y destino son la misma estación", type="warning"); return #despliega un mensaje de advertencia si origen y destino son la misma estación

    res = servicio.calcular_ruta(origen.value, destino.value, ascensor.value, hora.value) #le pedimos al servicio que nos calcule la ruta con los parámetros que le pasamos (origen, destino, ascensor y hora)
    resultado.clear() # limpia el resultado anterior para que no se acumulen los resultados de varias búsquedas
    if capa_ruta:
        mapa.remove_layer(capa_ruta) # si habia ua ruta dibujada anteriormente, la borramos para que no se acumulen
    if res is None:
        ui.notify("No existe ruta con esas condiciones", type="negative"); return # otro warning

    puntos = []
    for n in res.estaciones:
        e = servicio.ESTACIONES[n]
        puntos.append((e["latitud"], e["longitud"])) #listado de puntos que forman la ruta, para dibujarla en el mapa (append es como arraylist.add)

    capa_ruta = mapa.generic_layer(name="polyline", args=[puntos, {"color": "#1565C0", "weight": 9, "opacity": 0.8}]) #dibuja una linea azul que pasa por los puntos de la ruta
    with resultado:
        ui.label(f"⏱ {res.tiempo_total_min:.0f} min · {len(res.transbordos)} transbordo(s)").classes("font-bold") #formato del resultado de la ruta 
        with ui.timeline(side="right"):
            for n in res.estaciones:
                ui.timeline_entry(title=n)


