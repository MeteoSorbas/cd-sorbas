import json
import urllib.request
import http.cookiejar
from urllib.parse import urljoin
from datetime import datetime
from bs4 import BeautifulSoup

BASE_URL = "https://www.rfaf.es"

EQUIPOS_CD_SORBAS = [
    {
        "categoria": "Juvenil 1ª Andaluza",
        "competicion": "1ª Andaluza Juvenil F.S. · Almería",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=277016"
    },
    {
        "categoria": "Juvenil 2ª Andaluza",
        "competicion": "2ª Andaluza Juvenil F.S. · Almería",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=48666216"
    },
    {
        "categoria": "Cadete 2ª Andaluza",
        "competicion": "2ª Andaluza Cadete F.S. · Almería",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=2886066"
    },
    {
        "categoria": "Infantil 2ª Andaluza",
        "competicion": "2ª Andaluza Infantil F.S. · Almería",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=277015"
    },
    {
        "categoria": "Alevín 2ª Andaluza",
        "competicion": "2ª Andaluza Alevín F.S. · Almería",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=51"
    },
    {
        "categoria": "Benjamín 2ª Andaluza",
        "competicion": "2ª Andaluza Benjamín F.S. · Almería",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=52"
    },
    {
        "categoria": "Prebenjamín 2ª Andaluza",
        "competicion": "2ª Andaluza Prebenjamín F.S. · Almería",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=14340724"
    }
]

# Mantiene cookies de sesión como un navegador real
cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
opener.addheaders = [
    ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"),
    ("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
    ("Accept-Language", "es-ES,es;q=0.9"),
    ("Referer", "https://www.rfaf.es/pnfg/NPcd/NFG_VerClub?cod_primaria=1000118&codigo_club=2770")
]

def obtener_soup(url):
    with opener.open(url, timeout=25) as response:
        html = response.read().decode("iso-8859-15", errors="ignore")
        return BeautifulSoup(html, "html.parser")

def leer_datos_equipo(eq):
    posicion = "-"
    puntos = "-"
    ultimo_rival = "Ver en ficha RFAF"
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

        # Localiza los enlaces internos de clasificación y jornada dentro de la ficha del equipo
        for a in soup_eq.find_all("a", href=True):
            href = a["href"]
            if "NFG_VisClasificacion" in href and not url_clas:
                url_clas = urljoin(BASE_URL, href)
            elif ("NFG_CmpJornada" in href or "NFG_VisCalendario" in href) and not url_jor:
                url_jor = urljoin(BASE_URL, href)

        # 1. Extraer posición y puntos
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

        # 2. Extraer último resultado y próximo partido
        if url_jor:
            soup_jor = obtener_soup(url_jor)
            for tr in soup_jor.find_all("tr"):
                if "SORBAS" in tr.get_text(" ", strip=True).upper():
                    tds = [td.get_text(strip=True) for td in tr.find_all("td") if td.get_text(strip=True)]
                    if len(tds) >= 3:
                        local, centro, visitante = tds[0], tds[1], tds[2]
                        es_local = "SORBAS" in local.upper()
                        rival = visitante if es_local else local

                        if "-" in centro and any(c.isdigit() for c in centro):
                            ultimo_rival = rival
                            ultimo_resultado = centro
                        else:
                            prox_rival = rival
                            prox_hora = centro
                            if len(tds) >= 4:
                                prox_fecha = tds[3]

    except Exception as e:
        print(f"Aviso leyendo {eq['categoria']}: {e}")

    return {
        "categoria": eq["categoria"],
        "competicion": eq["competicion"],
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
    lista_final = [leer_datos_equipo(eq) for eq in EQUIPOS_CD_SORBAS]

    salida = {
        "club": "C.D. SORBAS",
        "escudo": "https://www.rfaf.es/pnfg/pimg/Clubes/00100_0002214457_Escudo_color.png",
        "ultima_actualizacion": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "estado_campo": "Sincronizado con RFAF (Club 2770)",
        "equipos": lista_final
    }

    with open("data/equipos.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
