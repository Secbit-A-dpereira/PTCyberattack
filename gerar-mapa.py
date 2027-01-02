#!/usr/bin/env python3
"""Gera o mapa real de distritos do PTCyberattack (SVG estático, sem tiles).

Fonte da geometria: Natural Earth admin-1 (domínio público), recortado para
Portugal em prt-distritos.geojson (simplificado). Este script projeta os
polígonos (equiretangular ajustada), com insets para Açores e Madeira, e
escreve o bloco SVG entre os marcadores MAPA-INICIO/MAPA-FIM do index.html,
mais a tabela de pontos (sedes de concelho) usada pelo JS.

Uso: python3 gerar-mapa.py
"""
import json, math, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
GEO = os.path.join(HERE, "prt-distritos.geojson")
INDEX = os.path.join(HERE, "index.html")

# viewBox 0 0 560 660. Continente à direita, insets à esquerda.
# Projeção: x = ox + (lon-lon0)*kx ; y = oy + (lat1-lat)*ky  (kx inclui cos(lat))
MAIN = dict(lon0=-9.75, lat1=42.35, ox=205, oy=8, kx=92, ky=112)     # continente
ACORES = dict(lon0=-31.6, lat1=39.85, ox=8, oy=26, kx=17.5, ky=26)   # inset
MADEIRA = dict(lon0=-17.45, lat1=33.15, ox=8, oy=212, kx=62, ky=78)  # inset
BOXES = {"Açores": (4, 8, 196, 128), "Madeira": (4, 196, 196, 118)}

NAMES = {"Azores": "Açores"}  # nome no Natural Earth -> nome no registo

# Sedes de concelho (lon, lat) dos casos locais — ponto na localidade da
# entidade, nunca local exato nem origem do ataque. Chave: id do incidente.
POINTS = {
    1: (-7.267, 40.537, "Guarda"), 4: (-9.142, 38.722, "Lisboa"),
    6: (-7.864, 40.359, "Oliveira do Hospital"), 9: (-7.597, 37.943, "Serpa"),
    10: (-8.477, 41.343, "Santo Tirso"), 12: (-8.410, 40.203, "Coimbra"),
    13: (-8.629, 41.158, "Porto"), 14: (-7.930, 37.019, "Faro"),
    15: (-8.654, 40.641, "Aveiro"), 20: (-8.625, 40.859, "Ovar"),
    26: (-8.427, 41.545, "Braga"), 27: (-8.548, 40.926, "Santa Maria da Feira"),
    29: (-9.381, 38.802, "Sintra"), 33: (-8.193, 41.366, "Felgueiras"),
    34: (-8.629, 41.158, "Porto"), 37: (-9.308, 38.698, "Oeiras"),
    38: (-7.909, 38.566, "Évora"), 39: (-8.214, 38.645, "Montemor-o-Novo"),
    48: (-16.924, 32.666, "Funchal"), 49: (-28.630, 38.654, "Angra do Heroísmo"),
    51: (-9.331, 38.937, "Mafra"), 58: (-27.220, 38.655, "Angra do Heroísmo"),
    61: (-8.160, 37.774, "Aljustrel"), 69: (-8.807, 39.744, "Leiria"),
    70: (-7.537, 38.425, "Reguengos de Monsaraz"), 71: (-7.416, 38.778, "Vila Viçosa"),
    72: (-8.292, 41.442, "Guimarães"), 75: (-8.888, 38.524, "Setúbal"),
    76: (-9.142, 38.722, "Lisboa"), 80: (-8.807, 39.744, "Leiria"),
    81: (-9.118, 38.743, "Lisboa"), 82: (-16.334, 33.060, "Porto Santo"),
    84: (-8.445, 40.576, "Águeda"), 88: (-9.142, 38.722, "Lisboa"),
    89: (-8.385, 37.252, "São Marcos da Serra"), 90: (-8.629, 41.158, "Porto"), 97: (-8.410, 40.203, "Coimbra"),
    105: (-7.909, 38.566, "Évora"),
}


def proj(p, lon, lat):
    return (p["ox"] + (lon - p["lon0"]) * p["kx"],
            p["oy"] + (lat - 0) * 0 + (p["lat1"] - lat) * p["ky"])


def ring_path(ring, p):
    pts = [proj(p, lon, lat) for lon, lat in ring]
    # remove pontos demasiado próximos no ecrã
    out = [pts[0]]
    for x, y in pts[1:]:
        if math.hypot(x - out[-1][0], y - out[-1][1]) >= 1.1:
            out.append((x, y))
    if len(out) < 3:
        return ""
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in out) + "Z"


def feature_path(geom, p, name=""):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    parts = []
    for poly in polys:
        # Madeira: só ilha principal + Porto Santo (fora Selvagens/Desertas,
        # que rebentariam o inset)
        if name == "Madeira" and max(lat for _, lat in poly[0]) < 32.2:
            continue
        for ring in poly:
            d = ring_path(ring, p)
            if d:
                parts.append(d)
    return "".join(parts)


def main():
    geo = json.load(open(GEO))
    paths, labels = [], []
    for f in geo["features"]:
        name = NAMES.get(f["properties"]["name"], f["properties"]["name"])
        p = ACORES if name == "Açores" else MADEIRA if name == "Madeira" else MAIN
        d = feature_path(f["geometry"], p, name)
        paths.append(
            f'<path class="dist" data-district="{name}" d="{d}" tabindex="0" role="button" '
            f'aria-label="{name}"><title>{name}</title></path>')
    for name, (x, y, w, h) in BOXES.items():
        paths.insert(0, f'<rect class="inset" x="{x}" y="{y}" width="{w}" height="{h}" rx="8"/>'
                        f'<text class="inset-label" x="{x + 8}" y="{y + 16}">{name}</text>')
    svg = ('<svg id="realMap" viewBox="0 0 560 660" role="group" '
           'aria-label="Mapa de Portugal por distrito — clica num distrito para filtrar">'
           + "".join(paths) + '<g id="mapPoints"></g></svg>')

    # Pontos projetados por id de incidente
    data = json.load(open(os.path.join(HERE, "data.json")))
    district_of = {i["id"]: i.get("district") for i in data["incidents"]}
    pts = {}
    for iid, (lon, lat, label) in POINTS.items():
        dist = district_of.get(iid)
        p = ACORES if dist == "Açores" else MADEIRA if dist == "Madeira" else MAIN
        x, y = proj(p, lon, lat)
        pts[iid] = [round(x, 1), round(y, 1), label]
    points_js = "const MAP_POINTS=" + json.dumps(pts, ensure_ascii=False) + ";"

    html = open(INDEX).read()
    html = re.sub(r"<!--MAPA-INICIO-->.*?<!--MAPA-FIM-->",
                  "<!--MAPA-INICIO-->" + svg + "<!--MAPA-FIM-->", html, flags=re.S)
    html = re.sub(r"const MAP_POINTS=\{.*?\};", points_js, html, flags=re.S)
    open(INDEX, "w").write(html)
    print(f"SVG {len(svg)} bytes, {len(paths)} paths, {len(pts)} pontos")


if __name__ == "__main__":
    main()
