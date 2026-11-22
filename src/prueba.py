from anyio import Path
import src.algoritmo as algoritmo
import src.servicio as servicio
from src.modelos import RedMetro

hora = "08:00"
buscador = algoritmo.Buscador_A_estrella(RedMetro(Path(__file__).parent / "datos.json", hora)) #crea un objeto de la clase Buscador_A_estrella con la red de metro cargada desde el archivo JSON
res = buscador.algoritmo(1, 17, 0) #le pedimos al servicio que nos calcule la ruta con los parámetros que le pasamos (origen, destino, y ascensor)
puntos = []
print(f"Ruta: {res}")


