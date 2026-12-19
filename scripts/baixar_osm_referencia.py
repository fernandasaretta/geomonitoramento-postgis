"""
Baixa do OpenStreetMap (Overpass API) as camadas de referência dos mapas, na caixa da sub-bacia:
- rodovias com sigla (ref = BR-xxx ou MT-xxx), para rotular as rodovias federais e estaduais
  (o SNV do DNIT só traz a BR-364 dentro da sub-bacia);
- localidades (place = city, town, village), para orientar a leitura do mapa.
Saídas (EPSG:4326): dados/brutos/osm/rodovias_ref.geojson e dados/brutos/osm/localidades.geojson.

Uso:
    python scripts\\baixar_osm_referencia.py
"""
import json
import os

import requests

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASTA = os.path.join(RAIZ, "dados", "brutos", "osm")
# Caixa da sub-bacia Papagaio e Sangue (lon/lat), igual à de baixar_osm.py
XMIN, YMIN, XMAX, YMAX = -59.00, -14.66, -57.09, -10.91
CAIXA = f"({YMIN},{XMIN},{YMAX},{XMAX})"
OVERPASS = "https://overpass-api.de/api/interpreter"


def consultar(q):
    r = requests.post(OVERPASS, data={"data": q}, timeout=300,
                      headers={"User-Agent": "piloto-geomonitoramento/1.0"})
    r.raise_for_status()
    return r.json()["elements"]


def salvar(nome, feicoes):
    os.makedirs(PASTA, exist_ok=True)
    with open(os.path.join(PASTA, nome), "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": feicoes}, f, ensure_ascii=False)
    print(f"osm/{nome}: {len(feicoes)} feições")


def main():
    vias = consultar(f'[out:json][timeout:240];way["highway"]["ref"~"^(BR|MT)-"]{CAIXA};out tags geom;')
    salvar("rodovias_ref.geojson", [{
        "type": "Feature",
        "properties": {"osm_id": el["id"], "ref": el["tags"].get("ref"), "highway": el["tags"].get("highway"),
                       "name": el["tags"].get("name"), "surface": el["tags"].get("surface")},
        "geometry": {"type": "LineString", "coordinates": [[p["lon"], p["lat"]] for p in el["geometry"]]},
    } for el in vias if el.get("type") == "way" and "geometry" in el])

    lugares = consultar(f'[out:json][timeout:120];node["place"~"^(city|town|village)$"]{CAIXA};out body;')
    salvar("localidades.geojson", [{
        "type": "Feature",
        "properties": {"osm_id": el["id"], "nome": el["tags"].get("name"), "place": el["tags"].get("place"),
                       "populacao": el["tags"].get("population")},
        "geometry": {"type": "Point", "coordinates": [el["lon"], el["lat"]]},
    } for el in lugares])


if __name__ == "__main__":
    main()
