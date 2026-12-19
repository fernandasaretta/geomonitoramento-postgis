"""Densidade de focos de calor (kernel quártico) em 2024 e 2025 na sub-bacia Papagaio e Sangue.
Usa os CSV nacionais do BDQueimadas (satélite de referência), com folga além do limite, para a borda da sub-bacia não ficar subestimada.
Uso: python-qgis.bat kernel_focos.py <pasta queimadas> <saida.tif> [raio_m]"""
import csv, glob, math, sys
import numpy as np
from osgeo import gdal, ogr, osr
gdal.UseExceptions()
PASTA, SAIDA = sys.argv[1:3]; R = float(sys.argv[3]) if len(sys.argv) > 3 else 10000.0
CEL = 500.0
PG = 'PG:host=localhost port=5432 user=postgres dbname=piloto_geomonitoramento'
ds = gdal.OpenEx(PG, gdal.OF_VECTOR); lyr = ds.ExecuteSQL("SELECT geom FROM base.sub_bacia WHERE bacia='Papagaio e Sangue'")
ft = lyr.GetNextFeature(); bacia = ft.GetGeometryRef().Clone(); x0, x1, y0, y1 = bacia.GetEnvelope()
m = R + 5000
x0 = math.floor((x0 - m) / CEL) * CEL; y0 = math.floor((y0 - m) / CEL) * CEL
x1 = math.ceil((x1 + m) / CEL) * CEL; y1 = math.ceil((y1 + m) / CEL) * CEL
nx, ny = int((x1 - x0) / CEL), int((y1 - y0) / CEL)
s4, su = osr.SpatialReference(), osr.SpatialReference(); s4.ImportFromEPSG(4326); su.ImportFromEPSG(31981)
for s in (s4, su): s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
tr = osr.CoordinateTransformation(s4, su); pts = []
for arq in sorted(glob.glob(PASTA + '/**/*.csv', recursive=True)):
    n = 0
    for l in csv.DictReader(open(arq, encoding='utf-8-sig')):
        lon, lat = float(l['lon']), float(l['lat'])
        if not (-60.5 < lon < -55.5 and -16 < lat < -9.5): continue
        x, y, _ = tr.TransformPoint(lon, lat)
        if x0 <= x < x1 and y0 <= y < y1: pts.append((x, y)); n += 1
    print('KK', arq.replace('\\', '/').split('/')[-1], n)
dens = np.zeros((ny, nx)); k = int(R // CEL) + 1
for x, y in pts:  # distância exata do foco ao centro de cada célula
    c, l = int((x - x0) / CEL), int((y1 - y) / CEL)
    c0, c1, l0, l1 = max(c - k, 0), min(c + k + 1, nx), max(l - k, 0), min(l + k + 1, ny)
    cx = x0 + (np.arange(c0, c1) + .5) * CEL; cy = y1 - (np.arange(l0, l1) + .5) * CEL
    u = ((cx[None, :] - x) ** 2 + (cy[:, None] - y) ** 2) / R ** 2
    dens[l0:l1, c0:c1] += np.where(u < 1, 3 / (math.pi * R ** 2) * (1 - u) ** 2, 0)
dens *= 1e8  # focos por 100 km2 no biênio
d = gdal.GetDriverByName('GTiff').Create(SAIDA, nx, ny, 1, gdal.GDT_Float32, ['COMPRESS=DEFLATE'])
d.SetGeoTransform((x0, CEL, 0, y1, 0, -CEL)); d.SetProjection(su.ExportToWkt()); d.GetRasterBand(1).WriteArray(dens); d.FlushCache()
# recorte para estatística dentro da sub-bacia
mk = gdal.GetDriverByName('MEM').Create('', nx, ny, 1, gdal.GDT_Byte); mk.SetGeoTransform(d.GetGeoTransform()); mk.SetProjection(d.GetProjection())
md = ogr.GetDriverByName('Memory').CreateDataSource('m'); ml = md.CreateLayer('m', su); f = ogr.Feature(ml.GetLayerDefn()); f.SetGeometry(bacia); ml.CreateFeature(f)
gdal.RasterizeLayer(mk, [1], ml, burn_values=[1]); v = dens[mk.ReadAsArray() == 1]
g = ogr.CreateGeometryFromWkt
dentro = sum(bacia.Contains(g(f'POINT({x} {y})')) for x, y in pts)
print('KK focos', len(pts), 'dentro da sub-bacia', dentro, 'integral na sub-bacia', round(v.sum() * CEL ** 2 / 1e8, 1), 'media', round(v.mean(), 2))
print('KK percentis', {p: round(float(np.percentile(v, p)), 1) for p in (10, 25, 50, 75, 90, 95, 99, 100)})
