import json
import re
import urllib.request
import http.cookiejar
from urllib.parse import urljoin
from datetime import datetime
from bs4 import BeautifulSoup

BASE_NPCD = "https://www.rfaf.es/pnfg/NPcd/"

EQUIPOS_CD_SORBAS = [
    {
        "categoria": "Juvenil 1ª Andaluza",
        "codigo_equipo": "277016"
    },
    {
        "categoria": "Juvenil 2ª Andaluza",
        "codigo_equipo": "48666216"
    },
    {
        "categoria": "Cadete 2ª Andaluza",
        "codigo_equipo": "2886066"
    },
    {
        "categoria": "Infantil 2ª Andaluza",
        "codigo_equipo": "277015"
    },
    {
        "categoria": "Alevín 2ª Andaluza",
        "codigo_equipo": "51"
    },
    {
        "categoria": "Benjamín 2ª Andaluza",
        "codigo_equipo": "52"
    },
    {
        "categoria": "Prebenjamín 2ª Andaluza",
        "codigo_equipo": "14340724"
    }
]

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
opener.addheaders = [
    ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"),
    ("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),
    ("Accept-Language", "es-ES,es;q=0.9"),
    ("Referer", "https://www.rfaf.es/pnfg/NPcd/NFG_VerClub?cod_primaria=1000118&codigo_club=2770")
]

def obtener_soup(url):
    with opener.open(url, timeout=25) as response:
        html = response.read().decode("iso-8859-15", errors="ignore")
        return BeautifulSoup(html, "html.parser"), html

def extraer_clasificacion(soup):
    for tr in soup.find_all("tr"):
        texto = tr.get_text(" ", strip=True).upper()
        if "SORBAS" in texto:
            celdas = [c.get_text(strip=True) for c in tr.find_all(["td", "th"]) if c.get_text(strip=True)]
            numeros = [c for c in celdas if c.isdigit()]
            if len(numeros) >= 3:
                pos = celdas[0] if celdas[0].isdigit() else numeros[0]
                pts = numeros[1] if celdas[0].isdigit() else numeros[0]
                pj = numeros[2] if len(numeros) > 2 else "-"
                pg = numeros[3] if len(numeros) > 3 else "-"
                pe = numeros[4] if len(numeros) > 4 else "-"
                pp = numeros[5] if len(numeros) > 5 else "-"
                return f"{pos}º", int(pts), f"PJ: {pj} | G: {pg} · E: {pe} · P: {pp}"
    return None, None, None

def extraer_partidos(soup):
    ultimo = None
    proximo = None

    for tr in soup.find_all("tr"):
        texto = tr.get_text(" ", strip=True).upper()
        if "SORBAS" not in texto:
            continue

        celdas = [c.get_text(" ", strip=True) for c in tr.find_all("td") if c.get_text(strip=True)]
        if len(celdas) < 3:
            continue

        idx_marcador = -1
        for i, c in enumerate(celdas):
            if re.match(r"^\d+\s*-\s*\d+$", c):
                idx_marcador = i
                break

        if idx_marcador >= 1 and idx_marcador + 1 < len(celdas):
            local = celdas[idx_marcador - 1]
            marcador = celdas[idx_marcador]
            visitante = celdas[idx_marcador + 1]
            if "SORBAS" in local.upper() or "SORBAS" in visitante.upper():
                es_local = "SORBAS" in local.upper()
                rival = visitante if es_local else local
                ultimo = {
                    "rival": rival,
                    "resultado": marcador,
                    "local": es_local
                }
        else:
            for i in range(len(celdas) - 2):
                if "SORBAS" in celdas[i].upper() or "SORBAS" in celdas[i + 2].upper():
                    es_local = "SORBAS" in celdas[i].upper()
                    rival = celdas[i + 2] if es_local else celdas[i]
                    proximo = {
                        "rival": rival,
                        "fecha": celdas[0] if re.search(r"\d{2}/\d{2}", celdas[0]) else "Próxima jornada",
                        "hora": celdas[i + 1] if ":" in celdas[i + 1] else "Horario por confirmar",
                        "lugar": "Pabellón Municipal de Sorbas" if es_local else "Visitante"
                    }
                    break

    return ultimo, proximo

def leer_datos_equipo(eq):
    codeq = eq["codigo_equipo"]
    # URL directa descubierta en el HTML de NFG_VisEquipos
    url_comp = f"{BASE_NPCD}NFG_VisCompeticiones_Equipo?cod_primaria=1000123&codequipo={codeq}&codtemporada=22"

    competicion_real = eq["categoria"]
    posicion = "-"
    puntos = "-"
    resumen_clas = "Sin datos de clasificación aún"
    ultimo_partido = {"rival": "Sin resultado registrado", "resultado": "- : -", "local": True}
    proximo_partido = {"rival": "Por definir", "fecha": "-", "hora": "-", "lugar": "Pabellón Municipal de Sorbas"}

    try:
        soup_comp, html_comp = obtener_soup(url_comp)

        # 1. Buscar nombre de la competición / grupo en la ficha de competición
        for tag in soup_comp.find_all(["h3", "h4", "h5", "strong", "td", "a"]):
            txt = tag.get_text(" ", strip=True)
            if ("ANDALUZA" in txt.upper() or "GRUPO" in txt.upper() or "COPA" in txt.upper()) and 10 < len(txt) < 100:
                competicion_real = txt
                break

        # 2. Extraer datos directamente si ya vienen en tablas dentro de NFG_VisCompeticiones_Equipo
        pos, pts, res = extraer_clasificacion(soup_comp)
        if pos:
            posicion, puntos, resumen_clas = pos, pts, res

        ult, prox = extraer_partidos(soup_comp)
        if ult:
            ultimo_partido = ult
        if prox:
            proximo_partido = prox

        # 3. Seguir enlaces internos hacia Clasificación y Jornada/Resultados si existen
        for a in soup_comp.find_all("a", href=True):
            href = a["href"]
            full_href = urljoin(BASE_NPCD, href)

            if "NFG_VisClasificacion" in href and posicion == "-":
                soup_c, _ = obtener_soup(full_href)
                p, pt, r = extraer_clasificacion(soup_c)
                if p:
                    posicion, puntos, resumen_clas = p, pt, r

            elif ("NFG_CmpJornada" in href or "NFG_VisCalendario" in href or "NFG_LstPartidos" in href):
                soup_j, _ = obtener_soup(full_href)
                u, pr = extraer_partidos(soup_j)
                if u:
                    ultimo_partido = u
                if pr:
                    proximo_partido = pr

    except Exception as e:
        print(f"Error en {eq['categoria']}: {e}")

    return {
        "categoria": eq["categoria"],
        "competicion": competicion_real,
        "posicion": posicion,
        "puntos": puntos,
        "resumen_clasificacion": resumen_clas,
        "url_rfaf": url_comp,
        "ultimo_partido": ultimo_partido,
        "proximo_partido": proximo_partido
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
