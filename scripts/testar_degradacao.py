"""
Teste: a degradação e o corte seletivo do DETER aparecem nas imagens entre duas secas?

Na TI Menkü e no entorno de 10 km, compara a mudança de cada índice entre as duas datas
dentro dos alertas DETER de degradação e corte seletivo (DEGRADACAO, CS_DESORDENADO,
CS_GEOMETRICO) com a mudança na floresta de referência (vegetação densa na primeira data,
a mais de 300 m de qualquer alerta DETER da série).

Índices e sensores:
  - Sentinel-2: NDVI (vermelho e NIR) e NDMI (NIR e SWIR 1,6 µm), 10 m
  - Landsat 8/9: NDVI e NDMI, 30 m
  - Sentinel-1: retroespalhamento VH em dB, 20 m

Só entram os alertas com data de visualização entre as duas imagens de cada sensor.
Um alerta conta como "detectado" quando a mudança média dentro dele passa do percentil 5
da referência (ou do percentil 95, se o índice sobe com o dano). A referência é a média da
mudança em blocos de 200 m x 200 m de floresta, para comparar média com média.

Saída: dados/processados/degradacao/teste_degradacao_menku.csv e tabela analise.teste_degradacao.

Uso (com o Python do QGIS):
    scripts\\gdal.bat python scripts\\testar_degradacao.py
"""
import csv
import os

import numpy as np
from osgeo import gdal, ogr

gdal.UseExceptions()
ogr.UseExceptions()

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRUTOS = os.path.join(RAIZ, "dados", "brutos")
SAIDA = os.path.join(RAIZ, "dados", "processados", "degradacao")
PG = "PG:host=localhost port=5432 user=postgres dbname=piloto_geomonitoramento"

TI = "Menkü"
CLASSES = ("DEGRADACAO", "CS_DESORDENADO", "CS_GEOMETRICO")
NDVI_DENSO = 0.70
BUFFER_REF_M = 300
BLOCO_REF_M = 200   # lado dos blocos de referência
SCL_INVALIDOS = [0, 1, 3, 8, 9, 10, 11]

SENSORES = {
    "Sentinel-2": {"pasta": "sentinel2/menku", "datas": ("2025-08-06", "2026-08-21"),
                   "red": "red", "nir": "nir", "swir": "swir16", "qa": "scl"},
    "Landsat": {"pasta": "landsat/menku", "datas": ("2025-07-15", "2026-08-27"),
                "red": "red", "nir": "nir08", "swir": "swir16", "qa": "qa_pixel"},
    "Sentinel-1": {"pasta": "sentinel1/menku", "datas": ("2025-08-23", "2026-08-25"), "vh": "vh"},
}


def ler(caminho, ref=None, alg="near"):
    """Lê a banda 1; com ref, reamostra para a grade de ref."""
    if ref is None:
        ds = gdal.Open(caminho)
        return ds.GetRasterBand(1).ReadAsArray().astype(np.float32), ds
    gt, w, h = ref.GetGeoTransform(), ref.RasterXSize, ref.RasterYSize
    lim = (gt[0], gt[3] + gt[5] * h, gt[0] + gt[1] * w, gt[3])
    ds = gdal.Warp("", caminho, format="MEM", outputBounds=lim, width=w, height=h, resampleAlg=alg)
    return ds.GetRasterBand(1).ReadAsArray().astype(np.float32), None


def rasterizar(ref, sql, atributo=None):
    """Grava polígonos do banco na grade de ref (valor = atributo, ou 1)."""
    drv = gdal.GetDriverByName("MEM")
    out = drv.Create("", ref.RasterXSize, ref.RasterYSize, 1, gdal.GDT_Int32)
    out.SetGeoTransform(ref.GetGeoTransform())
    out.SetProjection(ref.GetProjection())
    fonte = ogr.Open(PG)
    camada = fonte.ExecuteSQL(sql)
    opcoes = [f"ATTRIBUTE={atributo}"] if atributo else []
    gdal.RasterizeLayer(out, [1], camada, burn_values=[] if atributo else [1],
                        options=opcoes + ["ALL_TOUCHED=FALSE"])
    fonte.ReleaseResultSet(camada)
    return out.GetRasterBand(1).ReadAsArray()


def indices_opticos(cfg, data, ref):
    pasta = os.path.join(BRUTOS, cfg["pasta"])
    red, _ = ler(os.path.join(pasta, f"{data}_{cfg['red']}.tif"), ref)
    nir, _ = ler(os.path.join(pasta, f"{data}_{cfg['nir']}.tif"), ref)
    swir, _ = ler(os.path.join(pasta, f"{data}_{cfg['swir']}.tif"), ref, "bilinear")
    qa, _ = ler(os.path.join(pasta, f"{data}_{cfg['qa']}.tif"), ref)
    if cfg["qa"] == "scl":
        valido = ~np.isin(qa, SCL_INVALIDOS)
    else:
        # Landsat QA_PIXEL: bits 0 (sem dado), 1 (nuvem dilatada), 2 (cirros), 3 (nuvem), 4 (sombra)
        valido = (qa.astype(np.uint16) & 0b11111) == 0
        red, nir, swir = (b * 0.0000275 - 0.2 for b in (red, nir, swir))
    valido &= (red > 0) & (nir > 0) & (swir > 0)
    with np.errstate(divide="ignore", invalid="ignore"):
        ndvi = (nir - red) / (nir + red)
        ndmi = (nir - swir) / (nir + swir)
    ndvi[~valido] = np.nan
    ndmi[~valido] = np.nan
    return {"NDVI": ndvi, "NDMI": ndmi}


def vh_db(cfg, data, ref):
    v, _ = ler(os.path.join(BRUTOS, cfg["pasta"], f"{data}_vh.tif"), ref, "average")
    with np.errstate(divide="ignore", invalid="ignore"):
        db = 10 * np.log10(v)
    db[~(v > 0)] = np.nan
    return db


def medias_blocos(delta, referencia, px_bloco):
    """Média da mudança em blocos de px_bloco x px_bloco pixels com pelo menos 80% de referência.
    A comparação precisa ser de média contra média: a média de um alerta varia bem menos que um
    pixel isolado, ainda mais no radar, onde cada pixel tem muito ruído (speckle)."""
    h, w = delta.shape
    hb, wb = h // px_bloco, w // px_bloco
    ok = referencia & np.isfinite(delta)
    d = np.where(ok, delta, 0)[:hb * px_bloco, :wb * px_bloco]
    m = ok[:hb * px_bloco, :wb * px_bloco]
    soma = d.reshape(hb, px_bloco, wb, px_bloco).sum(axis=(1, 3))
    n = m.reshape(hb, px_bloco, wb, px_bloco).sum(axis=(1, 3))
    cheios = n >= 0.8 * px_bloco * px_bloco
    return soma[cheios] / n[cheios]


def avaliar(sensor, indice, delta, alertas_id, referencia, ids_validos, px_bloco):
    ref_vals = medias_blocos(delta, referencia, px_bloco)
    if ref_vals.size < 30:
        return None
    p5, p95 = np.percentile(ref_vals, [5, 95])
    medias = []
    for i in ids_validos:
        px = delta[(alertas_id == i) & np.isfinite(delta)]
        if px.size >= 5:
            medias.append(px.mean())
    medias = np.array(medias)
    if medias.size == 0:
        return None
    # Sentido do dano: o lado para onde a média dos alertas se afasta da referência
    cai = medias.mean() < np.median(ref_vals)
    detectados = (medias < p5).sum() if cai else (medias > p95).sum()
    d = (medias.mean() - ref_vals.mean()) / ref_vals.std()
    return {
        "sensor": sensor, "indice": indice,
        "alertas_avaliados": int(medias.size),
        "mudanca_media_alertas": round(float(medias.mean()), 4),
        "mudanca_media_referencia": round(float(ref_vals.mean()), 4),
        "limiar_referencia": round(float(p5 if cai else p95), 4),
        "alertas_detectados": int(detectados),
        "pct_detectados": round(100 * float(detectados) / medias.size, 1),
        "separacao_d": round(float(d), 2),
    }


def main():
    os.makedirs(SAIDA, exist_ok=True)
    s2 = SENSORES["Sentinel-2"]
    ref_s2 = gdal.Open(os.path.join(BRUTOS, s2["pasta"], f"{s2['datas'][0]}_red.tif"))
    resultados = []
    for sensor, cfg in SENSORES.items():
        d1, d2 = cfg["datas"]
        grade = gdal.Open(os.path.join(BRUTOS, cfg["pasta"],
                                       f"{d1}_{cfg.get('red', cfg.get('vh'))}.tif"))
        zona = rasterizar(grade, f"SELECT geom FROM base.area_piloto WHERE terrai_nome = '{TI}'")
        classes = ", ".join(f"'{c}'" for c in CLASSES)
        alertas_id = rasterizar(grade, (
            f"SELECT id, geom FROM analise.alertas_piloto WHERE terrai_nome = '{TI}' "
            f"AND classname IN ({classes}) AND view_date > '{d1}' AND view_date <= '{d2}'"), "id")
        ids = [i for i in np.unique(alertas_id) if i > 0]
        perto_alerta = rasterizar(grade, (
            f"SELECT ST_Buffer(geom, {BUFFER_REF_M}) AS geom FROM analise.alertas_piloto "
            f"WHERE terrai_nome = '{TI}'"))
        # Vegetação densa na primeira data, pelo NDVI do Sentinel-2 levado para a grade do sensor
        ndvi_s2_t1 = indices_opticos(s2, s2["datas"][0], grade)["NDVI"]
        referencia = (zona == 1) & (perto_alerta == 0) & (ndvi_s2_t1 >= NDVI_DENSO)

        if sensor == "Sentinel-1":
            deltas = {"VH (dB)": vh_db(cfg, d2, grade) - vh_db(cfg, d1, grade)}
        else:
            t1, t2 = indices_opticos(cfg, d1, grade), indices_opticos(cfg, d2, grade)
            deltas = {k: t2[k] - t1[k] for k in t1}
        for indice, delta in deltas.items():
            px_bloco = max(2, round(BLOCO_REF_M / grade.GetGeoTransform()[1]))
            r = avaliar(sensor, indice, delta, alertas_id, referencia, ids, px_bloco)
            if r:
                r.update({"data_1": d1, "data_2": d2, "alertas_no_periodo": len(ids)})
                resultados.append(r)
                print(r)

    campos = ["sensor", "indice", "data_1", "data_2", "alertas_no_periodo", "alertas_avaliados",
              "mudanca_media_alertas", "mudanca_media_referencia", "limiar_referencia",
              "alertas_detectados", "pct_detectados", "separacao_d"]
    csv_saida = os.path.join(SAIDA, "teste_degradacao_menku.csv")
    with open(csv_saida, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        w.writerows(resultados)
    gdal.VectorTranslate(PG, csv_saida, layerName="analise.teste_degradacao",
                         accessMode="overwrite", layerCreationOptions=["GEOMETRY_NAME=geom"],
                         options=["-oo", "AUTODETECT_TYPE=YES"])
    print(f"salvo: {csv_saida} e analise.teste_degradacao")


if __name__ == "__main__":
    main()
