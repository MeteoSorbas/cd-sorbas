import json
import re
import urllib.request
import http.cookiejar
from urllib.parse import urljoin
from datetime import datetime
from bs4 import BeautifulSoup

BASE_URL = "https://www.rfaf.es"

EQUIPOS_CD_SORBAS = [
    {
        "categoria": "Juvenil 1ª Andaluza",
        "competicion": "1ª Andaluza Juvenil F.S.",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=277016"
    },
    {
        "categoria": "Juvenil 2ª Andaluza",
        "competicion": "2ª Andaluza Juvenil F.S.",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=48666216"
    },
    {
        "categoria": "Cadete 2ª Andaluza",
        "competicion": "2ª Andaluza Cadete F.S.",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=2886066"
    },
    {
        "categoria": "Infantil 2ª Andaluza",
        "competicion": "2ª Andaluza Infantil F.S.",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=277015"
    },
    {
        "categoria": "Alevín 2ª Andaluza",
        "competicion": "2ª Andaluza Alevín F.S.",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=51"
    },
    {
        "categoria": "Benjamín 2ª Andaluza",
        "competicion": "2ª Andaluza Benjamín F.S.",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=52"
    },
    {
        "categoria": "Prebenjamín 2ª Andaluza",
        "competicion": "2ª Andaluza Prebenjamín F.S.",
        "url_equipo": "https://www.rfaf.es/pnfg/NPcd/NFG_VisEquipos?cod_primaria=1000119&Codigo_Equipo=14340724"
    }
]

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
opener.addheaders = [
    ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36"),
    ("Accept", "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8"),
    ("Accept-Language", "es-ES,es;q=0.9"),
    ("Referer", "https://www.rfaf.es/pnfg/NPcd/NFG_VerClub?cod_primaria=1000118&codigo_club=2770")
]

def obtener_soup(url):
    with opener.open(url, timeout=25) as response:
        html = response.read().decode("iso-8859-15", errors="ignore")
        return BeautifulSoup(html, "html.parser"), html

def extraer_clasificacion(soup):
    """Busca en todas las tablas de la página la fila del CD Sorbas en clasificación."""
    for tr in soup.find_all("tr"):
        texto = tr.get_text(" ", strip=True).upper()
        if "SORBAS" in texto:
            celdas = [c.get_text(strip=True) for c in tr.find_all(["td", "th"]) if c.get_text(strip=True)]
            # Una fila de clasificación suele tener: Posición, Equipo, Puntos, PJ, PG, PE, PP...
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
    """Busca partidos jugados (con marcador numérico) y próximos encuentros del CD Sorbas."""
    ultimo = None
    proximo = None

    for tr in soup.find_all("tr"):
        texto = tr.get_text(" ", strip=True).upper()
        if "SORBAS" not in texto:
            continue

        celdas = [c.get_text(" ", strip=True) for c in tr.find_all("td") if c.get_text(" ", strip=True)]
        if len(celdas) < 3:
            continue

        # Buscar celda que contenga un marcador tipo "3 - 1" o "3-1"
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
            # Si no hay marcador numérico, puede ser el próximo partido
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
    competicion_real = eq["competicion"]
    posicion = "-"
    puntos = "-"
    resumen_clas = "Sin datos de clasificación aún"
    ultimo_partido = {"rival": "Sin resultado registrado", "resultado": "- : -", "local": True}
    proximo_partido = {"rival": "Por definir", "fecha": "-", "hora": "-", "lugar": "Pabellón Municipal de Sorbas"}
    estado_lectura = "OK"

    try:
        soup_eq, html_bruto = obtener_soup(eq["url_equipo"])

        if len(html_bruto) < 1000 or "SORBAS" not in html_bruto.upper():
            estado_lectura = "BLOQUEADO_RFAF"

        # 1. Intentar capturar el nombre exacto de la competición/grupo dentro de la ficha
        for tag in soup_eq.find_all(["h3", "h4", "h5", "strong", "td"]):
            txt = tag.get_text(" ", strip=True)
            if ("ANDALUZA" in txt.upper() or "GRUPO" in txt.upper()) and len(txt) < 90:
                competicion_real = txt
                break

        # 2. Buscar enlaces internos a Clasificación y Jornada/Calendario
        url_clas = None
        url_jor = None
        for a in soup_eq.find_all("a", href=True):
            href = a["href"]
            if "NFG_VisClasificacion" in href and not url_clas:
                url_clas = urljoin(BASE_URL, href)
            elif ("NFG_CmpJornada" in href or "NFG_VisCalendario" in href) and not url_jor:
                url_jor = urljoin(BASE_URL, href)

        # Intentar sacar clasificación directamente de la ficha o de su enlace
        pos, pts, res = extraer_clasificacion(soup_eq)
        if not pos and url_clas:
            soup_clas, _ = obtener_soup(url_clas)
            pos, pts, res = extraer_clasificacion(soup_clas)

        if pos:
            posicion, puntos, resumen_clas = pos, pts, res

        # Intentar sacar partidos de la ficha o de su enlace de jornada
        ult, prox = extraer_partidos(soup_eq)
        if (not ult or not prox) and url_jor:
            soup_jor, _ = obtener_soup(url_jor)
            ult_j, prox_j = extraer_partidos(soup_jor)
            ult = ult or ult_j
            prox = prox or prox_j

        if ult:
            ultimo_partido = ult
        if prox:
            proximo_partido = prox

    except Exception as e:
        estado_lectura = f"ERROR: {str(e)[:40]}"

    return {
        "categoria": eq["categoria"],
        "competicion": competicion_real,
        "posicion": posicion,
        "puntos": puntos,
        "resumen_clasificacion": resumen_clas,
        "url_rfaf": eq["url_equipo"],
        "ultimo_partido": ultimo_partido,
        "proximo_partido": proximo_partido,
        "estado_debug": estado_lectura
    }

def main():
    lista_final = [leer_datos_equipo(eq) for eq in EQUIPOS_CD_SORBAS]
    bloqueado = any(e["estado_debug"] == "BLOQUEADO_RFAF" for e in lista_final)

    salida = {
        "club": "C.D. SORBAS",
        "escudo": "https://www.rfaf.es/pnfg/pimg/Clubes/00100_0002214457_Escudo_color.png",
        "ultima_actualizacion": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "estado_campo": "Aviso: RFAF bloqueó la IP de GitHub (requiere proxy)" if bloqueado else "Sincronizado con RFAF (Club 2770)",
        "equipos": lista_final
    }

    with open("data/equipos.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
