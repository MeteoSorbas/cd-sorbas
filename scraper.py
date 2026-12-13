import json
import urllib.request
from urllib.parse import urljoin
from datetime import datetime
from bs4 import BeautifulSoup

URL_CLUB = "https://www.rfaf.es/pnfg/NPcd/NFG_VerClub?cod_primaria=1000118&codigo_club=2770"
BASE_RFAF = "https://www.rfaf.es/pnfg/NPcd/"

def obtener_soup(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept-Language": "es-ES,es;q=0.9"
        }
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        html = response.read().decode("iso-8859-1", errors="ignore")
        return BeautifulSoup(html, "html.parser")

def extraer_equipos_desde_club():
    soup_club = obtener_soup(URL_CLUB)
    equipos_encontrados = []
    urls_vistas = set()

    # En NFG_VerClub, los equipos aparecen como enlaces hacia NFG_VisEquipos o NFG_CmpJornada / NFG_VisClasificacion
    for enlace in soup_club.find_all("a", href=True):
        href = enlace["href"]
        texto = enlace.get_text(" ", strip=True)

        if ("NFG_VisEquipos" in href or "codigo_equipo=" in href) and texto:
            url_equipo = urljoin(BASE_RFAF, href)
            if url_equipo in urls_vistas:
                continue
            urls_vistas.add(url_equipo)

            # Intentar sacar la competición del bloque/fila padre en la ficha del club
            contenedor_padre = enlace.find_parent(["tr", "div", "li"])
            competicion = "Competición RFAF"
            if contenedor_padre:
                texto_bloque = contenedor_padre.get_text(" | ", strip=True)
                partes = [p.strip() for p in texto_bloque.split("|") if p.strip() and texto not in p]
                if partes:
                    competicion = partes[0]

            equipos_encontrados.append({
                "nombre": texto,
                "competicion": competicion,
                "url_equipo": url_equipo
            })

    return equipos_encontrados

def procesar_equipo(eq):
    posicion = "-"
    puntos = "-"
    ultimo_rival = "Sin datos"
    ultimo_resultado = "- : -"
    es_local = True
    prox_rival = "Por definir"
    prox_fecha = "-"
    prox_hora = "-"
    prox_lugar = "Municipal de Sorbas"

    try:
        soup_eq = obtener_soup(eq["url_equipo"])

        # Buscar enlaces de Clasificación y Jornada dentro de la ficha del equipo
        url_clas = None
        url_jor = None

        for a in soup_eq.find_all("a", href=True):
            href = a["href"]
            if "NFG_VisClasificacion" in href and not url_clas:
                url_clas = urljoin(BASE_RFAF, href)
            elif "NFG_CmpJornada" in href and not url_jor:
                url_jor = urljoin(BASE_RFAF, href)

        # 1. Extraer posición y puntos de la tabla de clasificación
        if url_clas:
            soup_clas = obtener_soup(url_clas)
            for fila in soup_clas.find_all("tr"):
                if "SORBAS" in fila.get_text(" ", strip=True).upper():
                    celdas = [c.get_text(strip=True) for c in fila.find_all(["td", "th"]) if c.get_text(strip=True)]
                    # En RFAF: [Posición, Escudo/Equipo, Puntos, PJ, PG, PE, PP...]
                    if len(celdas) >= 3:
                        posicion = celdas[0] if "º" in celdas[0] else f"{celdas[0]}º"
                        # Buscar el primer número tras el nombre del equipo como puntos
                        for c in celdas[2:]:
                            if c.isdigit():
                                puntos = int(c)
                                break
                    break

        # 2. Extraer partido de la jornada actual/última
        if url_jor:
            soup_jor = obtener_soup(url_jor)
            for fila in soup_jor.find_all("tr"):
                if "SORBAS" in fila.get_text(" ", strip=True).upper():
                    celdas = [c.get_text(" ", strip=True) for c in fila.find_all("td") if c.get_text(strip=True)]
                    if len(celdas) >= 3:
                        local = celdas[0]
                        centro = celdas[1]
                        visitante = celdas[2]
                        es_local = "SORBAS" in local.upper()
                        rival = visitante if es_local else local

                        if "-" in centro and any(ch.isdigit() for ch in centro):
                            ultimo_rival = rival
                            ultimo_resultado = centro
                        else:
                            prox_rival = rival
                            prox_hora = centro
                            if len(celdas) >= 4:
                                prox_fecha = celdas[3]
                    break

    except Exception as e:
        print(f"Error procesando {eq['nombre']}: {e}")

    return {
        "categoria": eq["nombre"],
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
    }

def main():
    equipos_club = extraer_equipos_desde_club()
    resultados = [procesar_equipo(eq) for eq in equipos_club]

    datos_finales = {
        "ultima_actualizacion": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "estado_campo": "Sincronizado con RFAF (Club 2770)",
        "equipos": resultados
    }

    with open("data/equipos.json", "w", encoding="utf-8") as f:
        json.dump(datos_finales, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
