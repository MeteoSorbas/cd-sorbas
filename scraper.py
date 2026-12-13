import json
import re
import urllib.request
import urllib.parse
import http.cookiejar
from urllib.parse import urljoin
from datetime import datetime
from bs4 import BeautifulSoup

BASE_NPCD = "https://www.rfaf.es/pnfg/NPcd/"

EQUIPOS_CD_SORBAS = [
    {"categoria": "Juvenil 1ª Andaluza", "codigo_equipo": "277016"},
    {"categoria": "Juvenil 2ª Andaluza", "codigo_equipo": "48666216"},
    {"categoria": "Cadete 2ª Andaluza", "codigo_equipo": "2886066"},
    {"categoria": "Infantil 2ª Andaluza", "codigo_equipo": "277015"},
    {"categoria": "Alevín 2ª Andaluza", "codigo_equipo": "51"},
    {"categoria": "Benjamín 2ª Andaluza", "codigo_equipo": "52"},
    {"categoria": "Prebenjamín 2ª Andaluza", "codigo_equipo": "14340724"}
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
    try:
        with opener.open(url, timeout=15) as response:
            html = response.read().decode("iso-8859-15", errors="ignore")
            if "SORBAS" in html.upper() or "COMPETICI" in html.upper():
                return BeautifulSoup(html, "html.parser")
    except Exception:
        pass

    proxy_url = "https://api.allorigins.win/raw?url=" + urllib.parse.quote(url, safe="")
    req = urllib.request.Request(proxy_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as response:
        html = response.read().decode("utf-8", errors="ignore")
        return BeautifulSoup(html, "html.parser")

def buscar_partidos_en_soup(soup):
    ultimo = None
    proximo = None
    for tr in soup.find_all("tr"):
        texto = tr.get_text(" ", strip=True).upper()
        if "SORBAS" not in texto:
            continue

        celdas = [c.get_text(" ", strip=True) for c in tr.find_all("td") if c.get_text(" ", strip=True)]
        # Buscar celda que sea un marcador real tipo "4 - 2" o "4-2"
        for i, c in enumerate(celdas):
            if re.match(r"^\d+\s*-\s*\d+$", c) and i >= 1 and i + 1 < len(celdas):
                local = celdas[i - 1]
                visitante = celdas[i + 1]
                if ("SORBAS" in local.upper() or "SORBAS" in visitante.upper()) and not local.isdigit() and not visitante.isdigit():
                    es_local = "SORBAS" in local.upper()
                    rival = visitante if es_local else local
                    ultimo = {"rival": rival, "resultado": c, "local": es_local}
                    break
            elif re.match(r"^\d{2}:\d{2}$", c) and i >= 1 and i + 1 < len(celdas):
                local = celdas[i - 1]
                visitante = celdas[i + 1]
                if ("SORBAS" in local.upper() or "SORBAS" in visitante.upper()) and not local.isdigit() and not visitante.isdigit():
                    es_local = "SORBAS" in local.upper()
                    rival = visitante if es_local else local
                    fecha = next((x for x in celdas if re.search(r"\d{2}/\d{2}/\d{2,4}", x)), "Próxima jornada")
                    proximo = {
                        "rival": rival,
                        "fecha": fecha,
                        "hora": c,
                        "lugar": "Pabellón Municipal de Sorbas" if es_local else "Visitante"
                    }
                    break
    return ultimo, proximo

def analizar_grupo(url_grupo, grupo_nombre):
    balance = f"Temporada 2026-2027 · {grupo_nombre}" if grupo_nombre else "Temporada 2026-2027"
    ultimo = {"rival": "Consultar en RFAF", "resultado": "- : -", "local": True}
    proximo = {"rival": "Consultar calendario", "fecha": "-", "hora": "-", "lugar": "Pabellón Municipal de Sorbas"}

    try:
        soup_g = obtener_soup(url_grupo)

        # 1. Extraer PJ, PG, PE, PP de la fila de clasificación del CD Sorbas
        for tr in soup_g.find_all("tr"):
            if "SORBAS" in tr.get_text(" ", strip=True).upper():
                celdas = [c.get_text(strip=True) for c in tr.find_all("td") if c.get_text(strip=True)]
                nums = [c for c in celdas if c.isdigit()]
                # En clasificación RFAF: [Pos, Pts, PJ, PG, PE, PP, GF, GC]
                if len(nums) >= 6:
                    balance = f"PJ: {nums[2]} | G: {nums[3]} · E: {nums[4]} · P: {nums[5]}"
                    break

        # 2. Buscar partidos directamente en la ficha del grupo
        u, p = buscar_partidos_en_soup(soup_g)
        if u:
            ultimo = u
        if p:
            proximo = p

        # 3. Si faltan partidos, seguir enlace a NFG_CmpJornada dentro de la página del grupo
        if ultimo["resultado"] == "- : -":
            for a in soup_g.find_all("a", href=True):
                if "NFG_CmpJornada" in a["href"] or "NFG_VisCalendario" in a["href"]:
                    url_j = urljoin("https://www.rfaf.es", a["href"])
                    soup_j = obtener_soup(url_j)
                    uj, pj = buscar_partidos_en_soup(soup_j)
                    if uj:
                        ultimo = uj
                    if pj:
                        proximo = pj
                    break

    except Exception as e:
        print(f"Error analizando grupo {url_grupo}: {e}")

    return balance, ultimo, proximo

def leer_datos_equipo(eq):
    codeq = eq["codigo_equipo"]
    url_comp = f"{BASE_NPCD}NFG_VisCompeticiones_Equipo?cod_primaria=1000123&codequipo={codeq}&codtemporada=22"

    competicion_nombre = eq["categoria"]
    grupo_nombre = ""
    posicion = "-"
    puntos = "-"
    url_ficha_grupo = url_comp
    balance = "Temporada 2026-2027"
    ultimo_partido = {"rival": "Consultar en RFAF", "resultado": "- : -", "local": True}
    proximo_partido = {"rival": "Consultar calendario", "fecha": "-", "hora": "-", "lugar": "Pabellón Municipal de Sorbas"}

    try:
        soup_comp = obtener_soup(url_comp)
        primera_tabla = soup_comp.find("table")
        if primera_tabla:
            filas = primera_tabla.find_all("tr")
            for fila in filas[1:]:
                tds = fila.find_all("td")
                if len(tds) >= 5:
                    competicion_nombre = tds[0].get_text(strip=True)
                    grupo_nombre = tds[2].get_text(strip=True)
                    pts_txt = tds[3].get_text(strip=True)
                    pos_txt = tds[4].get_text(strip=True)

                    puntos = int(pts_txt) if pts_txt.isdigit() else "-"
                    posicion = f"{pos_txt}º" if pos_txt.isdigit() else "-"

                    if len(tds) >= 6:
                        enlace_grupo = tds[5].find("a", href=True)
                        if enlace_grupo:
                            url_ficha_grupo = urljoin("https://www.rfaf.es", enlace_grupo["href"])
                            balance, ultimo_partido, proximo_partido = analizar_grupo(url_ficha_grupo, grupo_nombre)
                    break

    except Exception as e:
        print(f"Error en {eq['categoria']}: {e}")

    comp_completa = f"{competicion_nombre} · {grupo_nombre}" if grupo_nombre else competicion_nombre

    return {
        "categoria": eq["categoria"],
        "competicion": comp_completa,
        "posicion": posicion,
        "puntos": puntos,
        "resumen_clasificacion": balance,
        "url_rfaf": url_ficha_grupo,
        "ultimo_partido": ultimo_partido,
        "proximo_partido": proximo_partido
    }

def main():
    lista_final = [leer_datos_equipo(eq) for eq in EQUIPOS_CD_SORBAS]

    salida = {
        "club": "C.D. SORBAS",
        "escudo": "https://www.rfaf.es/pnfg/pimg/Clubes/00100_0002214457_Escudo_color.png",
        "ultima_actualizacion": datetime.now().strftime("%d/%m/%Y %H:%M"),
        "estado_campo": "Sincronizado con RFAF (Temporada 2026-2027)",
        "equipos": lista_final
    }

    with open("data/equipos.json", "w", encoding="utf-8") as f:
        json.dump(salida, f, ensure_ascii=False, indent=2)

if __name__ == "__main__":
    main()
