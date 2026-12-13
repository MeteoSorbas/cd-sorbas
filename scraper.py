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
    # Intento 1: Conexión directa a RFAF
    try:
        with opener.open(url, timeout=15) as response:
            html = response.read().decode("iso-8859-15", errors="ignore")
            if "SORBAS" in html.upper() or "COMPETICI" in html.upper():
                return BeautifulSoup(html, "html.parser")
    except Exception:
        pass

    # Intento 2: Respaldo por proxy web si RFAF bloquea la IP de GitHub
    proxy_url = "https://api.allorigins.win/raw?url=" + urllib.parse.quote(url, safe="")
    req = urllib.request.Request(proxy_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as response:
        html = response.read().decode("utf-8", errors="ignore")
        return BeautifulSoup(html, "html.parser")

def extraer_partidos_grupo(url_grupo):
    ultimo = None
    proximo = None
    try:
        soup_g = obtener_soup(url_grupo)
        for tr in soup_g.find_all("tr"):
            texto = tr.get_text(" ", strip=True).upper()
            if "SORBAS" not in texto:
                continue

            celdas = [c.get_text(" ", strip=True) for c in tr.find_all("td") if c.get_text(" ", strip=True)]
            if len(celdas) < 3:
                continue

            # Buscar marcador numérico tipo "4 - 2"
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
                            "hora": celdas[i + 1] if ":" in celdas[i + 1] else "Por confirmar",
                            "lugar": "Pabellón Municipal de Sorbas" if es_local else "Visitante"
                        }
                        break
    except Exception as e:
        print(f"Error leyendo grupo {url_grupo}: {e}")

    return ultimo, proximo

def leer_datos_equipo(eq):
    codeq = eq["codigo_equipo"]
    url_comp = f"{BASE_NPCD}NFG_VisCompeticiones_Equipo?cod_primaria=1000123&codequipo={codeq}&codtemporada=22"

    competicion_nombre = eq["categoria"]
    grupo_nombre = ""
    posicion = "-"
    puntos = "-"
    url_ficha_grupo = url_comp
    ultimo_partido = {"rival": "Ver en ficha RFAF", "resultado": "- : -", "local": True}
    proximo_partido = {"rival": "Ver calendario", "fecha": "-", "hora": "-", "lugar": "Pabellón Municipal de Sorbas"}

    try:
        soup_comp = obtener_soup(url_comp)

        # La primera tabla corresponde a la temporada actual (2026-2027)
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
                            ult, prox = extraer_partidos_grupo(url_ficha_grupo)
                            if ult:
                                ultimo_partido = ult
                            if prox:
                                proximo_partido = prox
                    break

    except Exception as e:
        print(f"Error en {eq['categoria']}: {e}")

    comp_completa = f"{competicion_nombre} · {grupo_nombre}" if grupo_nombre else competicion_nombre

    return {
        "categoria": eq["categoria"],
        "competicion": comp_completa,
        "posicion": posicion,
        "puntos": puntos,
        "resumen_clasificacion": f"Temporada 2026-2027 · {grupo_nombre}" if grupo_nombre else "Temporada 2026-2027",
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
