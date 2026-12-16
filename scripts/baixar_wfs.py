"""
Baixa uma camada WFS (GeoServer) em páginas, para não esbarrar no teto de feições por pedido
(o SICAR devolve no máximo 10.000) nem em tempo esgotado em pedidos grandes (DETER).
Confere no fim se o total baixado bate com o número informado pelo servidor.

Uso:
    python scripts\\baixar_wfs.py <url_wfs> <camada> <xmin,ymin,xmax,ymax> <saida.geojson> [campo_ordem]

A caixa vai em lon/lat SIRGAS 2000 (EPSG:4674). A saída sai em EPSG:4674.
"""
import json
import os
import sys
import time

import requests

POR_PAGINA = 10000  # teto do SICAR; o DETER da sub-bacia cabe num pedido só
TENTATIVAS = 5


def pedir(url, params, espera_json=True):
    for tentativa in range(1, TENTATIVAS + 1):
        try:
            r = requests.get(url, params=params, timeout=600)
            r.raise_for_status()
            if espera_json and r.text.lstrip().startswith("<"):
                raise RuntimeError(r.text[:300])
            return r
        except Exception as e:
            if tentativa == TENTATIVAS:
                raise
            print(f"   tentativa {tentativa} falhou ({str(e)[:120]}); esperando")
            time.sleep(20 * tentativa)


def main():
    url, camada, caixa, saida = sys.argv[1:5]
    ordem = sys.argv[5] if len(sys.argv) > 5 else None
    xmin, ymin, xmax, ymax = caixa.split(",")
    base = {
        "service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": camada,
        # WFS 2.0 com EPSG:4674 em URN usa a ordem latitude, longitude
        "bbox": f"{ymin},{xmin},{ymax},{xmax},urn:ogc:def:crs:EPSG::4674",
    }
    r = pedir(url, {**base, "resultType": "hits"}, espera_json=False)
    total = int(r.text.split('numberMatched="')[1].split('"')[0])
    print(f"{camada}: {total} feições no servidor")

    feicoes, inicio = [], 0
    while inicio < total:
        params = {**base, "outputFormat": "application/json", "srsName": "EPSG:4674",
                  "count": POR_PAGINA, "startIndex": inicio}
        if ordem:
            params["sortBy"] = ordem
        lote = pedir(url, params).json().get("features", [])
        if not lote:
            break
        feicoes += lote
        inicio += len(lote)
        print(f"   {len(feicoes)} de {total}")

    # O id não basta: no DETER o mesmo gid aparece em feições diferentes (classe, data ou geometria).
    # Uma feição repetida pela paginação seria idêntica em tudo, então a conferência usa a feição inteira.
    distintas = {json.dumps([f.get("id"), f.get("properties"), f.get("geometry")], sort_keys=True)
                 for f in feicoes}
    if len(feicoes) != total or len(distintas) != total:
        raise SystemExit(f"Incompleto: {len(feicoes)} feições, {len(distintas)} distintas, servidor diz {total}")
    os.makedirs(os.path.dirname(os.path.abspath(saida)), exist_ok=True)
    with open(saida, "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": feicoes,
                   "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::4674"}}},
                  f, ensure_ascii=False)
    print(f"   salvo: {saida}")


if __name__ == "__main__":
    main()
