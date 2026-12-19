"""Mapa 2: uso e cobertura MapBiomas 2025 e conversão da vegetação nativa de 2015 a 2025, no layout do mapa 1."""
import sys

import numpy as np
from osgeo import gdal
from qgis.core import (QgsApplication, QgsColorRampShader, QgsLayoutExporter, QgsLayoutItemLabel,
                       QgsLayoutItemLegend, QgsLayoutItemMap, QgsLayoutItemShape, QgsLayoutPoint, QgsLayoutSize,
                       QgsLegendRenderer, QgsLegendStyle, QgsPalettedRasterRenderer, QgsProject, QgsRasterLayer,
                       QgsUnitTypes)
from qgis.PyQt.QtGui import QColor

PROJETO, PREVIA, PASTA = sys.argv[1], sys.argv[2], sys.argv[3]
M1, M2 = 'Mapa 1 - Pressão na sub-bacia', 'Mapa 2 - Uso do solo e conversão'

# 1. Raster do mapa 2
grupos = {1: (3, 6), 2: (4, 11, 12, 29), 3: (15,), 4: (20, 39, 41, 62), 5: (9, 21, 24, 25, 30), 6: (33,)}
nativa = (3, 4, 6, 11, 12, 29)
antropica = (9, 15, 20, 21, 24, 25, 30, 39, 41, 62)
d15 = gdal.Open(f'{PASTA}/mapbiomas_2015_sub_bacia_31981.tif')
d25 = gdal.Open(f'{PASTA}/mapbiomas_2025_sub_bacia_31981.tif')
assert d15.GetGeoTransform() == d25.GetGeoTransform(), 'grades diferentes'
a15 = d15.GetRasterBand(1).ReadAsArray(); a25 = d25.GetRasterBand(1).ReadAsArray()
out = np.zeros(a25.shape, dtype=np.uint8)
for k, v in grupos.items():
    out[np.isin(a25, v)] = k
conv = np.isin(a15, nativa) & np.isin(a25, antropica)
out[conv] = 7
saida = f'{PASTA}/mapbiomas_mapa2_2015_2025_31981.tif'
dst = gdal.GetDriverByName('GTiff').Create(saida, out.shape[1], out.shape[0], 1, gdal.GDT_Byte, ['COMPRESS=DEFLATE'])
dst.SetGeoTransform(d25.GetGeoTransform()); dst.SetProjection(d25.GetProjection())
b = dst.GetRasterBand(1); b.WriteArray(out); b.SetNoDataValue(0); dst = None
px = abs(d25.GetGeoTransform()[1] * d25.GetGeoTransform()[5]) / 1e4
print('conversão (ha):', round(conv.sum() * px), {k: round((out == k).sum() * px) for k in range(1, 8)})

app = QgsApplication([], False); app.initQgis()
P = QgsProject.instance(); assert P.read(PROJETO)
root = P.layerTreeRoot()
g1 = root.findGroup(M1)
def de_m1(nome): return [n.layer() for n in g1.findLayers() if n.layer().name() == nome][0]

# 2. Grupo do mapa 2: raster novo e cópias das camadas de referência do mapa 1
g2 = root.findGroup(M2)
if g2: [P.removeMapLayer(n.layer().id()) for n in g2.findLayers()]; root.removeChildNode(g2)
g2 = root.insertGroup(0, M2)
copias = []
for nome in ['TIs em análise e entorno de 10 km', 'Máscara fora da sub-bacia', 'Rótulo das rodovias',
             'Sede municipal (IBGE)', 'Rodovia federal (DNIT)', 'Rio (ANA, BHO)',
             'Limite das bacias Papagaio e Sangue (ANA)']:
    c = de_m1(nome).clone(); c.setName(nome); P.addMapLayer(c, False); g2.addLayer(c); copias.append(c)
ras = QgsRasterLayer(saida, 'Uso e cobertura 2025 e conversão (MapBiomas)')
assert ras.isValid()
classes = [(1, '#1f8d49', 'Formação florestal'), (2, '#7dc975', 'Savana e campo'), (3, '#edde8e', 'Pastagem'),
           (4, '#c27ba0', 'Lavoura temporária|(soja, algodão e outras)'), (5, '#ffefc3', 'Mosaico de usos|e outras áreas antrópicas'),
           (6, '#2532e4', 'Rio e lago'), (7, '#e31a1c', 'Vegetação nativa convertida|em uso antrópico, 2015 a 2025')]
ras.setRenderer(QgsPalettedRasterRenderer(ras.dataProvider(), 1,
                [QgsPalettedRasterRenderer.Class(v, QColor(c), l.replace('|', '\n')) for v, c, l in classes]))
P.addMapLayer(ras, False); g2.addLayer(ras)
# rios mais discretos sobre o raster
copias[5].setOpacity(0.7)
for c in copias:
    if c.name() == 'Máscara fora da sub-bacia': mask = c
g2.setItemVisibilityChecked(False)
g1.setItemVisibilityChecked(False)

# 3. Layout: cópia do mapa 1
lm = P.layoutManager()
if lm.layoutByName(M2): lm.removeLayout(lm.layoutByName(M2))
lay = lm.duplicateLayout(lm.layoutByName(M1), M2)
for it in lay.items():
    if isinstance(it, QgsLayoutItemMap) and it.id() == 'principal':
        it.setKeepLayerSet(True); it.setLayers([n.layer() for n in g2.findLayers()])
    elif isinstance(it, QgsLayoutItemLabel):
        t = it.text()
        if t.startswith('Vetores de pressão'):
            it.setText('Uso e cobertura da terra e conversão da vegetação nativa, 2015 a 2025')
        elif t.startswith('Fontes'):
            it.setText('Fontes dos dados: Uso e cobertura da terra: MapBiomas, Coleção 11, 30 m (2026). '
                       'Terras Indígenas: FUNAI (2026). Rodovia federal: DNIT, SNV (2026). '
                       'Localidades: IBGE (2022). Hidrografia e bacias: ANA, BHO 2017, 1:50.000. '
                       'Estados: IBGE (2022).\n\nConversão: pixel de vegetação nativa em 2015 '
                       '(floresta, savana, campo) com uso antrópico em 2025.\n\n'
                       'Projeção Universal Transversa de Mercator, fuso 21 S. Datum SIRGAS 2000. '
                       'Grade em coordenadas geográficas. Escala numérica 1:1.750.000 para impressão em A4.')
leg = [i for i in lay.items() if isinstance(i, QgsLayoutItemLegend)][0]
leg.setLinkedMap([i for i in lay.items() if isinstance(i, QgsLayoutItemMap) and i.id() == 'principal'][0])
rt = leg.model().rootGroup(); rt.removeAllChildren()
def lyr(nome): return [n.layer() for n in g2.findLayers() if n.layer().name() == nome][0]
itens = [('Sede municipal (IBGE)', 'Sede municipal (IBGE)'), ('Rodovia federal (DNIT)', 'Rodovia federal (DNIT)'),
         ('Rio (ANA, BHO)', 'Rio (ANA, BHO)'), ('Limite das bacias Papagaio e Sangue (ANA)', 'Limite das bacias|Papagaio e Sangue (ANA)'),
         ('TIs em análise e entorno de 10 km', None), ('Uso e cobertura 2025 e conversão (MapBiomas)', 'Uso e cobertura 2025|(MapBiomas)')]
for nome, rot in itens:
    n = rt.addLayer(lyr(nome))
    if rot: n.setCustomProperty('legend/title-label', rot)
for nome in ['Sede municipal (IBGE)', 'TIs em análise e entorno de 10 km']:
    QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(lyr(nome)), QgsLegendStyle.Hidden)
QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(ras), QgsLegendStyle.Subgroup)
# patch do rio igual ao mapa 1
pm1 = [i for i in lm.layoutByName(M1).items() if isinstance(i, QgsLayoutItemLegend)][0]
pr = pm1.model().rootGroup().findLayer(de_m1('Rio (ANA, BHO)')).patchShape()
rt.findLayer(lyr('Rio (ANA, BHO)')).setPatchShape(pr)
for n in rt.findLayers(): leg.model().refreshLayerLegend(n)
leg.setResizeToContents(True); leg.refresh(); leg.adjustBoxSize()
h = leg.rect().height(); leg.setResizeToContents(False)
leg.attemptResize(QgsLayoutSize(63, h, QgsUnitTypes.LayoutMillimeters))
topo = 89 + h + 4; alt = 286 - topo
for it in lay.items():
    if isinstance(it, QgsLayoutItemShape) and it.id() == 'caixa_fontes':
        it.attemptMove(QgsLayoutPoint(137, topo, QgsUnitTypes.LayoutMillimeters)); it.attemptResize(QgsLayoutSize(63, alt, QgsUnitTypes.LayoutMillimeters))
    elif isinstance(it, QgsLayoutItemLabel) and it.text().startswith('Fontes'):
        it.attemptMove(QgsLayoutPoint(140, topo + 3, QgsUnitTypes.LayoutMillimeters)); it.attemptResize(QgsLayoutSize(57, alt - 17, QgsUnitTypes.LayoutMillimeters))
print('legenda', round(h, 1), 'fontes', round(alt, 1))
P.write()
print('exportação', QgsLayoutExporter(lay).exportToImage(PREVIA, QgsLayoutExporter.ImageExportSettings()))
app.exitQgis()
