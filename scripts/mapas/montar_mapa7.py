"""Mapa 7: densidade de focos de calor (kernel) em 2024 e 2025 na sub-bacia (molde: layout do mapa 2).
Antes, rodar scripts/kernel_focos.py. Só salva o projeto com o argumento 'salvar'."""
import sys
import numpy as np
from osgeo import gdal
from qgis.core import *
from qgis.PyQt.QtGui import QColor
PROJETO, PREVIA, KERNEL, CLASSES = sys.argv[1:5]; SALVAR = 'salvar' in sys.argv[5:]
M1, M2, M7 = 'Mapa 1 - Pressão na sub-bacia', 'Mapa 2 - Uso do solo e conversão', 'Mapa 7 - Densidade de focos de calor'
LIM = [5, 10, 20, 40, 80]
CORES = ['#fdf1ed', '#fcc9b5', '#fb8a6a', '#e8402f', '#a50f15', '#3d0208']
ROT = ['Menos de 5', '5 a 10', '10 a 20', '20 a 40', '40 a 80', 'Mais de 80']
app = QgsApplication([], False); app.initQgis()
k = gdal.Open(KERNEL); a = k.GetRasterBand(1).ReadAsArray()
d = gdal.GetDriverByName('GTiff').Create(CLASSES, k.RasterXSize, k.RasterYSize, 1, gdal.GDT_Byte, ['COMPRESS=DEFLATE'])
d.SetGeoTransform(k.GetGeoTransform()); d.SetProjection(k.GetProjection()); c = (np.digitize(a, LIM) + 1).astype('uint8')
# fora da sub-bacia (com 400 m de folga, embaixo da linha do limite) fica sem valor
pg = gdal.OpenEx('PG:host=localhost port=5432 user=postgres dbname=piloto_geomonitoramento', gdal.OF_VECTOR)
sl = pg.ExecuteSQL("SELECT ST_Buffer(geom, 400) AS geom FROM base.sub_bacia WHERE bacia = 'Papagaio e Sangue'")
mk = gdal.GetDriverByName('MEM').Create('', k.RasterXSize, k.RasterYSize, 1, gdal.GDT_Byte); mk.SetGeoTransform(k.GetGeoTransform()); mk.SetProjection(k.GetProjection())
gdal.RasterizeLayer(mk, [1], sl, burn_values=[1], options=['ALL_TOUCHED=TRUE'])
c[mk.ReadAsArray() == 0] = 0
d.GetRasterBand(1).WriteArray(c); d.GetRasterBand(1).SetNoDataValue(0); d = None

P = QgsProject.instance(); assert P.read(PROJETO)
root = P.layerTreeRoot(); g1, g2 = root.findGroup(M1), root.findGroup(M2); lm = P.layoutManager()
def de(g, nome): return [n.layer() for n in g.findLayers() if n.layer().name() == nome][0]
g = root.findGroup(M7)
if g: [P.removeMapLayer(n.layer().id()) for n in g.findLayers()]; root.removeChildNode(g)
if lm.layoutByName(M7): lm.removeLayout(lm.layoutByName(M7))
g = root.insertGroup(0, M7); cam = {}
def add(l, nome): l.setName(nome); P.addMapLayer(l, False); cam[nome] = l; return l
TI, SED, ROD, RIO, LIMB, OUT = ('TIs em análise e entorno de 10 km', 'Sede municipal (IBGE)', 'Rodovia federal (DNIT)', 'Rio (ANA, BHO)',
                                'Limite das bacias Papagaio e Sangue (ANA)', 'Outras Terras Indígenas (FUNAI)')
for n in [TI, 'Máscara fora da sub-bacia', 'Rótulo das rodovias', SED, ROD, RIO, LIMB]: add(de(g2, n).clone(), n)
o = add(de(g1, OUT).clone(), OUT)  # só o contorno, para a densidade aparecer dentro das TIs
s = QgsFillSymbol(); s.changeSymbolLayer(0, QgsSimpleLineSymbolLayer(QColor('#1b7837'), 0.5)); o.setRenderer(QgsSingleSymbolRenderer(s))
NK = 'Focos por 100 km², 2024 e 2025 (kernel)'
ras = add(QgsRasterLayer(CLASSES, 'x'), NK); assert ras.isValid()
ras.setRenderer(QgsPalettedRasterRenderer(ras.dataProvider(), 1, [QgsPalettedRasterRenderer.Class(i + 1, QColor(c), r) for i, (c, r) in enumerate(zip(CORES, ROT))]))
ordem = [TI, 'Máscara fora da sub-bacia', 'Rótulo das rodovias', SED, ROD, RIO, LIMB, OUT, NK]
for n in ordem: g.addLayer(cam[n])
g.setItemVisibilityChecked(False)

lay = lm.duplicateLayout(lm.layoutByName(M2), M7)
ms = [i for i in lay.items() if isinstance(i, QgsLayoutItemMap) and i.scale() < 5e6]
mapa = max(ms, key=lambda i: i.rect().width())
mapa.setKeepLayerSet(True); mapa.setLayers([cam[n] for n in ordem])
for it in lay.items():
    if isinstance(it, QgsLayoutItemLabel):
        t = it.text()
        if t.startswith('Uso e cobertura da terra'): it.setText('Densidade de focos de calor, 2024 e 2025')
        elif t.startswith('Terras Indígenas Manoki'): it.setText('Sub-bacia Papagaio e Sangue, bacia do Juruena (MT)')
        elif t.startswith('Fontes'):
            it.setText('Fontes dos dados:\nFocos de calor: INPE, BDQueimadas (2026)\nHidrografia e bacias: ANA, BHO (2017)\nLocalidades e estados: IBGE (2022)\n'
                       'Rodovia federal: DNIT, SNV (2026)\nTerras Indígenas: FUNAI (2026)\n\nDensidade: kernel quártico, raio de 10 km,\n'
                       'total de focos dos dois anos\n\nProjeção UTM, fuso 21 S\nDatum SIRGAS 2000\nEscala 1:1.750.000')
leg = [i for i in lay.items() if isinstance(i, QgsLayoutItemLegend)][0]
leg.setLinkedMap(mapa); rt = leg.model().rootGroup(); patch = rt.findLayer(de(g2, RIO)).patchShape(); rt.removeAllChildren()
for nome, rot in [(SED, None), (ROD, None), (RIO, None), (LIMB, 'Limite das bacias|Papagaio e Sangue (ANA)'), (TI, None),
                  (OUT, 'Outras Terras|Indígenas (FUNAI)'), (NK, 'Focos por 100 km²,|2024 e 2025 (INPE)')]:
    n = rt.addLayer(cam[nome])
    if rot: n.setCustomProperty('legend/title-label', rot)
QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(cam[TI]), QgsLegendStyle.Hidden)
QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(ras), QgsLegendStyle.Subgroup)
rt.findLayer(cam[RIO]).setPatchShape(patch)
nk = rt.findLayer(ras); ns = leg.model().layerOriginalLegendNodes(nk)
QgsMapLayerLegendUtils.setLegendNodeOrder(nk, [i for i, x in enumerate(ns) if x.data(0) in ROT])  # sem a linha "Banda 1"
for n in rt.findLayers(): leg.model().refreshLayerLegend(n)
print('exportação', QgsLayoutExporter(lay).exportToImage(PREVIA, QgsLayoutExporter.ImageExportSettings()))
if SALVAR: print('salvo', P.write())
