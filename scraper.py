import json
import re
import urllib.request
import urllib.parse
import http.cookiejar
from urllib.parse import urljoin, parse_qs, urlparse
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
            if "SORBAS" in html.upper() or "JORNADA" in html.upper() or "COMPETICI" in html.upper():
                return BeautifulSoup(html, "html.parser")
    except Exception:
        pass

    proxy_url = "https://api.allorigins.win/raw?url=" + urllib.parse.quote(url, safe="")
    req = urllib.request.Request(proxy_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as response:
        html = response.read().decode("utf-8", errors="ignore")
        return BeautifulSoup(html, "html.parser")

def extraer_partidos_de_tabla(soup):
    ultimo = None
    proximo = None

    for tr in soup.find_all("tr"):
        texto = tr.get_text(" ", strip=True).upper()
        if "SORBAS" not in texto:
            continue

        celdas = [c.get_text(" ", strip=True) for c in tr.find_all("td") if c.get_text(" ", strip=True)]
        if len(celdas) < 3:
            continue

        # 1. Buscar marcador numérico ("4 - 2", "4-2", "10 - 1")
        for i, c in enumerate(celdas):
            if re.match(r"^\d+\s*-\s*\d+$", c) and i >= 1 and i + 1 < len(celdas):
                local = celdas[i - 1]
                visitante = celdas[i + 1]
                if ("SORBAS" in local.upper() or "SORBAS" in visitante.upper()) and not local.isdigit() and not visitante.isdigit():
                    es_local = "SORBAS" in local.upper()
                    rival = visitante if es_local else local
                    ultimo = {"rival": rival, "resultado": c, "local": es_local}
                    break

        # 2. Buscar partido pendiente (sin marcador numérico)
        if not proximo:
            for i in range(len(celdas)):
                if "SORBAS" in celdas[i].upper() and not celdas[i].isdigit():
                    candidatos_rival = [
                        celdas[j] for j in range(len(celdas))
                        if j != i and not celdas[j].isdigit()
                        and not re.match(r"^[\d:/\-\s]+$", celdas[j])
                        and "ANDALUZA" not in celdas[j].upper()
                        and "GRUPO" not in celdas[j].upper()
                        and len(celdas[j]) > 2
                    ]
                    if candidatos_rival:
                        rival = candidatos_rival[0]
                        es_local = i < celdas.index(rival)
                        fecha = next((x for x in celdas if re.search(r"\d{2}/\d{2}", x)), "Próxima jornada")
                        hora = next((x for x in celdas if re.match(r"^\d{2}:\d{2}$", x)), "Por confirmar")
                        if not ultimo or ultimo["rival"] != rival:
                            proximo = {
                                "rival": rival,
                                "fecha": fecha,
                                "hora": hora,
                                "lugar": "Pabellón Municipal de Sorbas" if es_local else "Visitante"
                            }
                            break

    return ultimo, proximo

def consultar_grupo_y_jornada(codcomp, codgrupo, grupo_nombre):
    balance = f"Temporada 2026-2027 · {grupo_nombre}" if grupo_nombre else "Temporada 2026-2027"
    ultimo = {"rival": "Sin partido reciente", "resultado": "- : -", "local": True}
    proximo = {"rival": "Por definir", "fecha": "-", "hora": "-", "lugar": "Pabellón Municipal de Sorbas"}

    # A. Clasificación oficial
    url_clas = f"{BASE_NPCD}NFG_VisClasificacion?cod_primaria=1000120&codcompeticion={codcomp}&codgrupo={codgrupo}"
    try:
        soup_clas = obtener_soup(url_clas)
        for tr in soup_clas.find_all("tr"):
            if "SORBAS" in tr.get_text(" ", strip=True).upper():
                celdas = [c.get_text(strip=True) for c in tr.find_all("td") if c.get_text(strip=True)]
                nums = [c for c in celdas if c.isdigit()]
                if len(nums) >= 6:
                    balance = f"PJ: {nums[2]} | G: {nums[3]} · E: {nums[4]} · P: {nums[5]}"
                break
    except Exception:
        pass

    # B. Jornada completa pasando codcompeticion + codgrupo
    url_jor = f"{BASE_NPCD}NFG_CmpJornada?cod_primaria=1000120&codcompeticion={codcomp}&codgrupo={codgrupo}&cod_agrupacion=1&Sch_Tipo_Juego=3"
    try:
        soup_jor = obtener_soup(url_jor)
        u, p = extraer_partidos_de_tabla(soup_jor)
        if u:
            ultimo = u
        if p:
            proximo = p

        # Si en la jornada actual no hay resultado jugado, mirar la jornada anterior en el desplegable
        if ultimo["resultado"] == "- : -":
            select_jor = soup_jor.find("select", {"name": re.compile(r"jornada", re.I)})
            if select_jor:
                opciones = select_jor.find_all("option")
                idx_sel = next((i for i, opt in enumerate(opciones) if opt.has_attr("selected")), -1)
                if idx_sel > 0:
                    val_anterior = opciones[idx_sel - 1].get("value")
                    if val_anterior:
                        url_jor_ant = f"{BASE_NPCD}NFG_CmpJornada?cod_primaria=1000120&codcompeticion={codcomp}&codgrupo={codgrupo}&cod_jornada={val_anterior}&jornada={val_anterior}"
                        soup_ant = obtener_soup(url_jor_ant)
                        u_ant, _ = extraer_partidos_de_tabla(soup_ant)
                        if u_ant:
                            ultimo = u_ant
    except Exception as e:
        print(f"Error jornada {codgrupo}: {e}")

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
    ultimo_partido = {"rival": "Sin partido reciente", "resultado": "- : -", "local": True}
    proximo_partido = {"rival": "Por definir", "fecha": "-", "hora": "-", "lugar": "Pabellón Municipal de Sorbas"}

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

                    # Extraer codcompeticion de la celda 0 y codgrupo de la celda 2 o 5
                    codcomp = ""
                    enlace_comp = tds[0].find("a", href=True)
                    if enlace_comp:
                        qs_c = parse_qs(urlparse(enlace_comp["href"]).query)
                        codcomp = qs_c.get("codcompeticion", [""])[0]

                    if len(tds) >= 6:
                        enlace_grupo = tds[5].find("a", href=True)
                        if enlace_grupo:
                            url_ficha_grupo = urljoin("https://www.rfaf.es", enlace_grupo["href"])
                            qs_g = parse_qs(urlparse(url_ficha_grupo).query)
                            codgrupo = qs_g.get("codgrupo", [None])[0]
                            if codgrupo:
                                balance, ultimo_partido, proximo_partido = consultar_grupo_y_jornada(codcomp, codgrupo, grupo_nombre)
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
