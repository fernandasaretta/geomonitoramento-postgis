"""
Baixa as bases da análise regional (vetores de pressão e hidrografia) na caixa do piloto.

Fontes (serviços públicos, sem conta):
- ANA: Base Hidrográfica Ottocodificada 2017 1:50.000 (áreas e trechos de drenagem), SNIRH ArcGIS;
  na caixa do piloto e nas bacias Otto 448 e 449 inteiras
- EPE (Webmap EPE, com dados ANEEL e ANP): geração, subestações e linhas de transmissão,
  existentes e planejadas; áreas sob contrato de petróleo e gás; bacias sedimentares
- DNIT: Sistema Nacional de Viação, rodovias (GeoServer vgeo, WFS)

Saída: dados/brutos/<fonte>/<nome>.geojson, em SIRGAS 2000 geográfico (EPSG:4674).
Camadas sem feição na caixa não geram arquivo.

Uso:
    python scripts\\baixar_vetores_regionais.py
"""
import json
import os
import time

import requests

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(RAIZ, "dados", "brutos")

# Caixa envolvente: sub-bacia Papagaio e Sangue (mesma de carregar_bases.ps1)
BBOX = (-59.00, -14.66, -57.09, -10.91)

ANA = "https://www.snirh.gov.br/arcgis/rest/services/SPR"
EPE = "https://gisepeprd2.epe.gov.br/arcgis/rest/services/SMA"

CAMADAS_ARCGIS = [
    ("ana", "bho50k_area_drenagem", f"{ANA}/BHO2017_50K_AREADRENAGEM/FeatureServer/0"),
    ("ana", "bho50k_trecho_drenagem", f"{ANA}/BHO2017_50K_TRECHODRENAGEM/FeatureServer/0"),
]
EXISTENTE = ["eol", "ufv", "uhe", "pch", "cgh", "ute_biomassa", "ute_fossil", "ute_nuclear",
             "subestacoes", "linhas_transmissao"]
for i, nome in enumerate(EXISTENTE):
    CAMADAS_ARCGIS.append(("energia", f"{nome}_existente",
                           f"{EPE}/Webmap_EPE_Sistema_Eletrico_Existente/MapServer/{i}"))
    CAMADAS_ARCGIS.append(("energia", f"{nome}_planejado",
                           f"{EPE}/Webmap_EPE_Sistema_Eletrico_Planejado/MapServer/{i}"))
CAMADAS_ARCGIS += [
    ("anp", "areas_sob_contrato", f"{EPE}/Webmap_EPE_Exploracao_e_Producao_de_Petroleo_e_Gas/MapServer/1"),
    ("anp", "oferta_permanente_concessao", f"{EPE}/Webmap_EPE_Exploracao_e_Producao_de_Petroleo_e_Gas/MapServer/7"),
    ("anp", "bacias_sedimentares", f"{EPE}/Webmap_EPE_Exploracao_e_Producao_de_Petroleo_e_Gas/MapServer/24"),
    ("energia", "plantas_etanol", f"{EPE}/Webmap_EPE_Biocombustiveis/MapServer/0"),
    ("energia", "plantas_biodiesel", f"{EPE}/Webmap_EPE_Biocombustiveis/MapServer/1"),
    ("energia", "bases_combustiveis", f"{EPE}/Webmap_EPE_Infraestrutura_de_Combustiveis_Liquidos/MapServer/0"),
]

# Bacias inteiras (nível 3 de Otto Pfafstetter) que contêm as duas TIs:
# 448 = Rio do Sangue; 449 = alto Juruena (inclui 4494, Rio Papagaio).
# A sub-bacia da análise regional sai daqui, por recorte de COBACIA.
BACIAS_OTTO = ("448", "449")
ONDE_OTTO = " OR ".join(f"COBACIA LIKE '{c}%'" for c in BACIAS_OTTO)
CAMADAS_OTTO = [
    ("ana", "bho50k_area_drenagem_448_449", f"{ANA}/BHO2017_50K_AREADRENAGEM/FeatureServer/0"),
    ("ana", "bho50k_trecho_drenagem_448_449", f"{ANA}/BHO2017_50K_TRECHODRENAGEM/FeatureServer/0"),
]

DNIT_WFS = "https://servicos.dnit.gov.br/dnitgeo/geoserver/vgeo/wfs"
CAMADAS_WFS = [
    ("dnit", "snv_rodovias", "vgeo:vw_snv_rod"),
]


def filtro(onde=None):
    if onde:
        return {"where": onde}
    return {
        "where": "1=1",
        "geometry": ",".join(map(str, BBOX)),
        "geometryType": "esriGeometryEnvelope",
        "inSR": 4674,
        "spatialRel": "esriSpatialRelIntersects",
    }


def pedir(url, params, timeout=180, tentativas=4):
    for t in range(1, tentativas + 1):
        try:
            r = requests.get(url, params=params, timeout=timeout)
            r.raise_for_status()
            j = r.json()
            if "error" in j:
                raise RuntimeError(j["error"])
            return j
        except Exception:
            if t == tentativas:
                raise
            time.sleep(10 * t)


def baixar_arcgis(url, onde=None):
    """Pede primeiro a lista de ids e depois as feições em blocos de ids.
    Paginar por deslocamento (resultOffset) repete e pula feições no servidor da ANA,
    mesmo com ordenação."""
    ids = pedir(f"{url}/query", {**filtro(onde), "returnIdsOnly": "true", "f": "json"}).get("objectIds") or []
    ids = sorted(set(ids))
    feicoes, bloco, i = [], 200, 0
    while i < len(ids):
        parte = ids[i:i + bloco]
        try:
            j = pedir(f"{url}/query", {
                "objectIds": ",".join(map(str, parte)),
                "outFields": "*", "outSR": 4674, "returnGeometry": "true", "f": "geojson",
            }, tentativas=2)
        except Exception:
            # Polígonos pesados estouram o tempo do servidor: tenta de novo com bloco menor
            if bloco <= 10:
                raise
            bloco //= 2
            continue
        feicoes += j.get("features", [])
        i += len(parte)
    if len(feicoes) != len(ids):
        raise RuntimeError(f"vieram {len(feicoes)} feições para {len(ids)} ids")
    return feicoes


def baixar_wfs(base, tipo):
    params = {
        "service": "WFS", "version": "1.0.0", "request": "GetFeature",
        "typeName": tipo, "outputFormat": "application/json", "srsName": "EPSG:4674",
        "bbox": ",".join(map(str, BBOX)) + ",EPSG:4674",
    }
    r = requests.get(base, params=params, timeout=300)
    r.raise_for_status()
    return r.json().get("features", [])


def salvar(fonte, nome, feicoes):
    if not feicoes:
        print(f"  {fonte}/{nome}: nenhuma feição na caixa")
        return
    pasta = os.path.join(BRUTOS, fonte)
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, f"{nome}.geojson")
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": feicoes}, f, ensure_ascii=False)
    print(f"  {fonte}/{nome}: {len(feicoes)} feições")


def main():
    for fonte, nome, url in CAMADAS_ARCGIS:
        try:
            salvar(fonte, nome, baixar_arcgis(url))
        except Exception as e:
            print(f"  {fonte}/{nome}: FALHOU ({e})")
    for fonte, nome, url in CAMADAS_OTTO:
        try:
            salvar(fonte, nome, baixar_arcgis(url, ONDE_OTTO))
        except Exception as e:
            print(f"  {fonte}/{nome}: FALHOU ({e})")
    for fonte, nome, tipo in CAMADAS_WFS:
        try:
            salvar(fonte, nome, baixar_wfs(DNIT_WFS, tipo))
        except Exception as e:
            print(f"  {fonte}/{nome}: FALHOU ({e})")


if __name__ == "__main__":
    main()
