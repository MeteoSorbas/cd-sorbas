import json
import urllib.request
from urllib.parse import urljoin
from datetime import datetime
from bs4 import BeautifulSoup

URL_CLUB = "https://www.rfaf.es/pnfg/NPcd/NFG_VerClub?cod_primaria=1000118&codigo_club=2770"
BASE_URL = "https://www.rfaf.es"

def obtener_soup(url):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "es-ES,es;q=0.9"
        }
    )
    with urllib.request.urlopen(req, timeout=25) as response:
        html = response.read().decode("iso-8859-15", errors="ignore")
        return BeautifulSoup(html, "html.parser")

def obtener_equipos_club():
    soup = obtener_soup(URL_CLUB)
    equipos = []

    # Buscamos exactamente la tabla de equipos del HTML de NFG_VerClub
    for fila in soup.find_all("tr"):
        enlace = fila.find("a", href=lambda h: h and "NFG_VisEquipos" in h)
        if enlace:
            celdas = fila.find_all("td")
            nombre_equipo = enlace.get_text(strip=True)
            categoria = celdas[1].get_text(strip=True) if len(celdas) > 1 else "Fútbol Sala"
            url_equipo = urljoin(BASE_URL, enlace["href"])

            equipos.append({
                "nombre": nombre_equipo,
                "categoria": categoria,
                "url_equipo": url_equipo
            })

    return equipos

def leer_datos_equipo(eq):
    posicion = "-"
    puntos = "-"
    ultimo_rival = "Sin partido registrado"
    ultimo_resultado = "- : -"
    es_local = True
    prox_rival = "Por definir"
    prox_fecha = "-"
    prox_hora = "-"
    prox_lugar = "Pabellón Municipal de Sorbas"

    try:
        soup_eq = obtener_soup(eq["url_equipo"])

        url_clas = None
        url_jor = None

        # Dentro de NFG_VisEquipos buscamos los enlaces a Clasificación y Jornada/Calendario
        for a in soup_eq.find_all("a", href=True):
            href = a["href"]
            if "NFG_VisClasificacion" in href and not url_clas:
                url_clas = urljoin(BASE_URL, href)
            elif ("NFG_CmpJornada" in href or "NFG_VisCalendario" in href) and not url_jor:
                url_jor = urljoin(BASE_URL, href)

        # 1. Leer Clasificación
        if url_clas:
            soup_clas = obtener_soup(url_clas)
            for tr in soup_clas.find_all("tr"):
                if "SORBAS" in tr.get_text(" ", strip=True).upper():
                    tds = [td.get_text(strip=True) for td in tr.find_all("td") if td.get_text(strip=True)]
                    if len(tds) >= 3:
                        posicion = tds[0] if "º" in tds[0] else f"{tds[0]}º"
                        for val in tds[2:]:
                            if val.isdigit():
                                puntos = int(val)
                                break
                    break

        # 2. Leer Último y Próximo partido
        if url_jor:
            soup_jor = obtener_soup(url_jor)
            for tr in soup_jor.find_all("tr"):
                if "SORBAS" in tr.get_text(" ", strip=True).upper():
                    tds = [td.get_text(" ", strip=True) for td in tr.find_all("td") if td.get_text(strip=True)]
                    if len(tds) >= 3:
                        local, centro, visitante = tds[0], tds[1], tds[2]
                        es_local = "SORBAS" in local.upper()
                        rival = visitante if es_local else local

                        # Si en el centro hay un resultado numérico (ej. 4 - 2)
                        if "-" in centro and any(c.isdigit() for c in centro):
                            ultimo_rival = rival
                            ultimo_resultado = centro
                        else:
                            prox_rival = rival
                            prox_hora = centro
                            if len(tds) >= 4:
                                prox_fecha = tds[3]

    except Exception as e:
        print(f"Error en {eq['categoria']}: {e}")

    return {
        "categoria": eq["categoria"],
        "competicion": "Fútbol Sala · Delegación Almería",
        "posicion": posicion,
        "puntos": puntos,
        "url_rfaf": eq["url_equipo"],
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
    equipos_detectados = obtener_equipos_club()
    lista_final = [leer_datos_equipo(eq) for eq in equipos_detectados]

    salida = {
        "club": "C.D. SORBAS",
        "escudo": "https://www.rfaf.es/pnfg/pimg/Clubes/00100_0002214457_Escudo_color.png",
        "ultima_actualizacion": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "estado_campo": "Sincronizado automáticamente con RFAF (Club 2770)",
        "equipos": lista_final
    }

    with open("data/equipos.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
