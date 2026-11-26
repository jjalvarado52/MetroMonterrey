from anyio import Path
import src.algoritmo as algoritmo
import src.servicio as servicio
from src.modelos import RedMetro

hora = "08:00"
buscador = algoritmo.Buscador_A_estrella(RedMetro(Path(__file__).parent / "datos.json", hora)) #crea un objeto de la clase Buscador_A_estrella con la red de metro cargada desde el archivo JSON
res = buscador.algoritmo(1, 17, 0) #le pedimos al servicio que nos calcule la ruta con los parámetros que le pasamos (origen, destino, y ascensor)
puntos = []
print(f"Ruta: {res}")


redmetro = modelos.RedMetro(Path(__file__).parent / "datos.json", hora.value)
COLORES = {1: "#f2c200", 2: "#2E9E44", 3: "#D62828"}    #TODO: el color en el JSON es muy redundante y si esta escrito en español, aun mas


ya = set()# ya = ya dibujadas para no dibujar dos veces la misma conexión (set() es un conjunto vacío)
siguientes_lineas = set()
lineas_dibujadas = set()
def dibujar_red(inicio : modelos.Estacion):
    sig : modelos.Estacion = inicio #tomamos la primera estación para empezar a dibujar la red
    sigo : bool = 1
    while(sigo):
        sigo = 0
        if sig.id_nodo not in ya:   #para no dibujar dos veces una estacion
                mapa.generic_layer(name="circleMarker", args=[
                        (sig.latitud, sig.longitud),
                        {"radius": 5,  # transbordos más grandes
                        "color": "black", "fillColor": "white", "fillOpacity": 1, "weight": 2}])
                ya.add(sig.id_nodo)

        for c in sig.conexiones:
            if (not c.estacion_destino in ya):
                if(c.estacion_destino.id_nodo == sig.id_nodo and not( c.estacion_destino.id_linea in lineas_dibujadas or c.estacion_destino.id_linea in siguientes_lineas)): #si la estación destino no es la misma que la actual y no ha sido dibujada antes
                    lineas_dibujadas.add(c.estacion_destino.id_linea) #la agregamos a la lista de lineas dibujadas para no dibujarla otra vez
                    siguientes_lineas.add(c.estacion_destino) #la agregamos a la lista de estaciones siguientes para dibujarla después
                else:
                    mapa.generic_layer(name="polyline", args=[
                        [(sig.latitud, sig.longitud), (c.estacion_destino.latitud, c.estacion_destino.longitud)],
                        {"color": COLORES[1], "weight": 10}])
                    sig = c.estacion_destino
                    sigo = 1

    for n in siguientes_lineas: #dibujamos las estaciones siguientes que no han sido dibujadas una vez hemos terminado de pintar la linea completa
        dibujar_red(siguientes_lineas.pop()) #llamamos a la función dibujar_red con la siguiente estación de la lista de estaciones siguientes

dibujar_red(redmetro.estaciones[1])     


preventDefault();fire("contextmenu_sobre_estacion", new Map([["x", this.originalEvent.pageX], ["y", this.originalEvent.pageY], ["id", ' + str(e.id_nodo) + ']]), propagate?: Boolean)}

