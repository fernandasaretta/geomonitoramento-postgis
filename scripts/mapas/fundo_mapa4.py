"""Fundo do mapa 4: mesma data Sentinel-2 (24/07/2026), recorte maior que o da detecção, 20 m, falsa cor."""
import os, sys
import requests
from osgeo import gdal
gdal.UseExceptions()
gdal.SetConfigOption("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
gdal.SetConfigOption("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")
gdal.SetConfigOption("GDAL_HTTP_MAX_RETRY", "4")
PASTA = sys.argv[1]
DATA = "2026-07-24"
UTM = (358000, 8537000, 484000, 8663000)
LONLAT = (-58.32, -13.24, -57.15, -12.08)
r = requests.post("https://earth-search.aws.element84.com/v1/search", timeout=60, json={
    "collections": ["sentinel-2-l2a"], "bbox": list(LONLAT),
    "datetime": f"{DATA}T00:00:00Z/{DATA}T23:59:59Z", "limit": 50})
r.raise_for_status()
cenas = r.json()["features"]
print("cenas", [(c["id"], round(c["properties"]["eo:cloud_cover"], 1)) for c in cenas])
saidas = []
for banda in ("swir16", "nir", "red"):
    dst = os.path.join(PASTA, f"manoki_{DATA}_fundo_mapa4_{banda}.tif")
    gdal.Warp(dst, ["/vsicurl/" + c["assets"][banda]["href"] for c in cenas], dstSRS="EPSG:31981",
              outputBounds=UTM, xRes=20, yRes=20, resampleAlg="average", srcNodata=0, dstNodata=0,
              creationOptions=["COMPRESS=DEFLATE", "PREDICTOR=2", "TILED=YES"], multithread=True)
    saidas.append(dst); print(banda, os.path.getsize(dst) // 1000000, "MB")
gdal.BuildVRT(os.path.join(PASTA, f"manoki_{DATA}_fundo_mapa4_falsacor.vrt"), saidas, separate=True)
print("ok")
