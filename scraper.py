import json
import urllib.request
from datetime import datetime
from bs4 import BeautifulSoup

# Pega aquí los equipos reales del CD Sorbas y sus enlaces directos en rfaf.es
EQUIPOS_RFAF = [
    {
        "categoria": "Senior",
        "competicion": "Segunda Andaluza Almería",
        "url_clasificacion": "PEGA_AQUI_LA_URL_DE_CLASIFICACION_RFAF_SENIOR",
        "url_jornada": "PEGA_AQUI_LA_URL_DE_JORNADA_RFAF_SENIOR"
    },
    {
        "categoria": "Juvenil",
        "competicion": "Tercera Andaluza Juvenil",
        "url_clasificacion": "PEGA_AQUI_LA_URL_DE_CLASIFICACION_RFAF_JUVENIL",
        "url_jornada": "PEGA_AQUI_LA_URL_DE_JORNADA_RFAF_JUVENIL"
    }
    # Añade aquí Cadete, Infantil, Alevín, etc. copiando el mismo bloque
]

def obtener_html(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=15) as response:
        return BeautifulSoup(response.read().decode('utf-8', errors='ignore'), 'html.parser')

def extraer_datos_sorbas():
    lista_equipos = []

    for eq in EQUIPOS_RFAF:
        posicion = "-"
        puntos = 0
        ultimo_rival = "Pendiente"
        ultimo_resultado = "- : -"
        es_local = True
        prox_rival = "Por definir"
        prox_fecha = "-"
        prox_hora = "-"
        prox_lugar = "Municipal de Sorbas"

        try:
            # 1. Leer clasificación buscando la fila que contenga "SORBAS"
            soup_clas = obtener_html(eq["url_clasificacion"])
            for fila in soup_clas.find_all("tr"):
                texto_fila = fila.get_text(" ", strip=True).upper()
                if "SORBAS" in texto_fila:
                    celdas = [c.get_text(strip=True) for c in fila.find_all(["td", "th"])]
                    # Normalmente celda 0 = Posición, celda 2 = Puntos (ajustable según tabla RFAF)
                    if len(celdas) >= 3:
                        posicion = celdas[0] + "º"
                        puntos = celdas[2]
                    break

            # 2. Leer partidos buscando "SORBAS" en la jornada
            soup_jor = obtener_html(eq["url_jornada"])
            for fila in soup_jor.find_all("tr"):
                texto_fila = fila.get_text(" ", strip=True).upper()
                if "SORBAS" in texto_fila:
                    celdas = [c.get_text(strip=True) for c in fila.find_all("td")]
                    if len(celdas) >= 3:
                        local, marcador, visitante = celdas[0], celdas[1], celdas[2]
                        es_local = "SORBAS" in local.upper()
                        rival = visitante if es_local else local
                        if "-" in marcador and any(char.isdigit() for char in marcador):
                            ultimo_rival = rival
                            ultimo_resultado = marcador
                        else:
                            prox_rival = rival
                            prox_hora = marcador
        except Exception as e:
            print(f"Error leyendo {eq['categoria']}: {e}")

        lista_equipos.append({
            "categoria": eq["categoria"],
            "competicion": eq["competicion"],
            "posicion": posicion,
            "puntos": puntos,
            "ultimo_partido": {
                "rival": ultimo_rival,
                "resultado": ultimo_resultado,
                "local": es_local
            },
            "proximo_partido": {
                "rival": prox_rival,
                "fecha": prox_fecha,
                "hora": prox_hora,
                "lugar": prox_lugar
            }
        })

    datos_finales = {
        "ultima_actualizacion": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "estado_campo": "Datos sincronizados automáticamente con RFAF",
        "equipos": lista_equipos
    }

    with open("data/equipos.json", "w", encoding="utf-8") as f:
        json.dump(datos_finales, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    extraer_datos_sorbas()
