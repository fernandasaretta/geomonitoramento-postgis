"""Mapa 4: detecção própria Sentinel-2 comparada ao DETER no entorno da TI Manoki (molde: layout quadrado do mapa 3)."""
import sys
from qgis.core import *
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont

PROJETO, PREVIA, GPKG, VRT = sys.argv[1:5]
M3, M4 = 'Mapa 3 - Mineração e petróleo no entorno', 'Mapa 4 - Detecção Sentinel-2 e DETER'
app = QgsApplication([], False); app.initQgis()
P = QgsProject.instance(); assert P.read(PROJETO)
root = P.layerTreeRoot(); g3 = root.findGroup(M3)
U = QgsUnitTypes.LayoutMillimeters
def de(grupo, nome): return [n.layer() for n in grupo.findLayers() if n.layer().name() == nome][0]

g4 = root.findGroup(M4)
if g4: [P.removeMapLayer(n.layer().id()) for n in g4.findLayers()]; root.removeChildNode(g4)
g4 = root.insertGroup(0, M4)
camadas = {}
def add(lyr, nome):
    lyr.setName(nome); P.addMapLayer(lyr, False); camadas[nome] = lyr; return lyr

for nome in ['Rótulo das rodovias', 'Sede municipal (IBGE)', 'Rodovia federal (DNIT)', 'Rio (ANA, BHO)',
             'Outras Terras Indígenas (FUNAI)', 'TIs em análise e entorno de 10 km']:
    add(de(g3, nome).clone(), nome)
tis = camadas['TIs em análise e entorno de 10 km']
# TI e entorno em dourado, para não confundir com o vermelho do DETER nem com o preto da rodovia
def linha(cor, larg, estilo='solid', externo=False):
    sl = QgsSimpleLineSymbolLayer.create({'line_color': cor, 'line_width': str(larg), 'line_style': estilo})
    if externo: sl.setRingFilter(QgsLineSymbolLayer.ExteriorRingOnly)
    return sl
def simb(*camadas_simb):
    s = QgsFillSymbol(); s.deleteSymbolLayer(0)
    for c in camadas_simb: s.appendSymbolLayer(c)
    return s
r = tis.renderer().clone()
for i, c in enumerate(r.categories()):
    if c.value() == 'ti':
        r.updateCategoryLabel(i, 'TI Manoki'); r.updateCategorySymbol(i, simb(linha('255,255,255', 1.8), linha('217,164,0', 1.0)))
    else:
        r.updateCategoryLabel(i, 'Entorno de 10 km')
        r.updateCategorySymbol(i, simb(linha('255,255,255', 0.8, externo=True), linha('217,164,0', 0.8, 'dash', externo=True)))
tis.setRenderer(r)
tl = tis.labeling().settings(); tf_ = tl.format(); tf_.setColor(QColor('#7a5a00')); tl.setFormat(tf_)
ob = tl.obstacleSettings(); ob.setIsObstacle(True); ob.setType(QgsLabelObstacleSettings.PolygonBoundary); ob.setFactor(2.0)
tl.setObstacleSettings(ob)  # o nome do rio não fica em cima do limite da TI
tis.setLabeling(QgsVectorLayerSimpleLabeling(tl))

# extensão: TI Manoki e entorno, quadrado com folga
manoki = QgsGeometry.unaryUnion([f.geometry() for f in tis.getFeatures() if 'Manoki' in str(f.attributes())])
bb = manoki.boundingBox()
lado = max(bb.width(), bb.height()) * 1.06
escala = int(-(-lado / 0.190 // 10000) * 10000)
cx, cy = bb.center().x(), bb.center().y()
meio = 0.190 * escala / 2
ext = QgsRectangle(cx - meio, cy - meio, cx + meio, cy + meio)
print('escala', escala)
ot = camadas['Outras Terras Indígenas (FUNAI)']
area_vis = sum(f.geometry().intersection(QgsGeometry.fromRect(ext)).area() for f in ot.getFeatures(QgsFeatureRequest().setFilterRect(ext)))
print('outras TIs dentro do mapa (ha):', round(area_vis / 10000, 1))
if area_vis < 2000 * 10000:  # só uma lasca no canto (Utiariti, ~1.300 ha sob a película): sai do mapa e da legenda
    P.removeMapLayer(ot.id()); del camadas['Outras Terras Indígenas (FUNAI)']

def grava(geom, camada):
    mem = QgsVectorLayer(f'Polygon?crs={tis.crs().authid()}', camada, 'memory')
    ft = QgsFeature(); ft.setGeometry(geom); mem.dataProvider().addFeatures([ft])
    o = QgsVectorFileWriter.SaveVectorOptions(); o.driverName = 'GPKG'; o.layerName = camada
    o.actionOnExistingFile = QgsVectorFileWriter.CreateOrOverwriteLayer
    QgsVectorFileWriter.writeAsVectorFormatV3(mem, GPKG, P.transformContext(), o)
    return QgsVectorLayer(f'{GPKG}|layername={camada}', camada, 'ogr')

uni = QgsGeometry.unaryUnion([f.geometry() for f in tis.getFeatures()])
gr = QgsRectangle(ext); gr.grow(20000)
vel = add(grava(QgsGeometry.fromRect(gr).difference(uni), 'pelicula_mapa4'), 'Película fora do entorno')
vel.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': '255,255,255,110', 'outline_style': 'no'})))
ret = add(grava(QgsGeometry.fromRect(ext), 'area_mapa4'), 'Área do mapa 4')
ret.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': '0,0,0,0', 'outline_color': '#e31a1c', 'outline_width': '0.3'})))

# DETER: contorno ciano com halo escuro
dt = add(QgsVectorLayer(f'{GPKG}|layername=deter_desmatamento', '', 'ogr'), 'Desmatamento no DETER (INPE)')
s = QgsFillSymbol(); s.changeSymbolLayer(0, QgsSimpleLineSymbolLayer(QColor('#3b0000'), 0.8))
s.appendSymbolLayer(QgsSimpleLineSymbolLayer(QColor('#ff1a1a'), 0.45))
dt.setRenderer(QgsSingleSymbolRenderer(s))

# detecção própria por tipo
d2 = add(QgsVectorLayer(f'{GPKG}|layername=deteccao_s2', '', 'ogr'), 'Perda de vegetação detectada (Sentinel-2)')
expr = "CASE WHEN \"tipo\" = 'possivel_desmatamento_novo' THEN 'novo' ELSE 'aberta' END"
d2.setRenderer(QgsCategorizedSymbolRenderer(expr, [
    QgsRendererCategory('novo', QgsFillSymbol.createSimple({'color': '#ffe600', 'outline_color': '#ffe600', 'outline_width': '0.2'}),
                        'Possível|desmatamento novo'),
    QgsRendererCategory('aberta', QgsFillSymbol.createSimple({'color': '#ff5a00', 'outline_color': '#ff5a00', 'outline_width': '0.2'}),
                        'Mudança em área já|aberta, descartada|pelo filtro PRODES')]))

# imagem Sentinel-2 em falsa cor, data 2
img = add(QgsRasterLayer(VRT, ''), 'Imagem Sentinel-2 de 24/07/2026')
ren = QgsMultiBandColorRenderer(img.dataProvider(), 1, 2, 3)
for b, setter in ((1, ren.setRedContrastEnhancement), (2, ren.setGreenContrastEnhancement), (3, ren.setBlueContrastEnhancement)):
    lo, hi = img.dataProvider().cumulativeCut(b, 0.02, 0.98, ext, 400000)
    ce = QgsContrastEnhancement(img.dataProvider().dataType(b))
    ce.setContrastEnhancementAlgorithm(QgsContrastEnhancement.StretchToMinimumMaximum)
    ce.setMinimumValue(lo); ce.setMaximumValue(hi); setter(ce)
img.setRenderer(ren)

cor = add(grava(QgsGeometry(), 'cores_imagem_mapa4'), 'Imagem Sentinel-2 em falsa cor')
cor.setRenderer(QgsCategorizedSymbolRenderer('1', [
    QgsRendererCategory('v', QgsFillSymbol.createSimple({'color': '#3cb93c', 'outline_style': 'no'}), 'Vegetação'),
    QgsRendererCategory('s', QgsFillSymbol.createSimple({'color': '#e59ad6', 'outline_style': 'no'}), 'Solo exposto,|pasto e lavoura')]))

# nome do rio ao lado da linha, não em cima (o rio corre junto do limite da TI)
rio = camadas['Rio (ANA, BHO)']; rl = rio.labeling().settings()
lst = rl.lineSettings(); lst.setPlacementFlags(QgsLabeling.LinePlacementFlag.AboveLine | QgsLabeling.LinePlacementFlag.BelowLine); rl.setLineSettings(lst)
rl.dist = 1.6; rl.distUnits = QgsUnitTypes.RenderMillimeters
rio.setLabeling(QgsVectorLayerSimpleLabeling(rl))

# sede municipal: nenhuma no quadro, sai do mapa e da legenda
sed = camadas['Sede municipal (IBGE)']
if not any(True for _ in sed.getFeatures(QgsFeatureRequest().setFilterRect(ext))):
    P.removeMapLayer(sed.id()); del camadas['Sede municipal (IBGE)']; print('sem sede no quadro')

ordem = ['Rótulo das rodovias', 'Sede municipal (IBGE)', 'TIs em análise e entorno de 10 km', 'Película fora do entorno',
         'Desmatamento no DETER (INPE)', 'Perda de vegetação detectada (Sentinel-2)', 'Rodovia federal (DNIT)',
         'Rio (ANA, BHO)', 'Outras Terras Indígenas (FUNAI)', 'Imagem Sentinel-2 de 24/07/2026']
ordem = [n for n in ordem if n in camadas]
for nome in ordem: g4.addLayer(camadas[nome])
g4.addLayer(ret); g4.addLayer(cor)
g4.setItemVisibilityChecked(False)

# layout copiado do mapa 3
lm = P.layoutManager()
if lm.layoutByName(M4): lm.removeLayout(lm.layoutByName(M4))
lay = lm.duplicateLayout(lm.layoutByName(M3), M4)
mapa = [i for i in lay.items() if isinstance(i, QgsLayoutItemMap) and i.id() == 'principal'][0]
mapa.setKeepLayerSet(True); mapa.setLayers([camadas[n] for n in ordem])
mapa.setExtent(ext); mapa.setScale(escala)
mapa.grid().setIntervalX(0.1); mapa.grid().setIntervalY(0.1)
for it in lay.items():
    if isinstance(it, QgsLayoutItemMap) and it.id() != 'principal':
        ctx = []
        for l in it.layers():
            if l.name().startswith('Área do mapa'): continue
            if l.name().startswith('TIs (contexto'):
                l = add(l.clone(), 'TIs (contexto mapa 4)'); l.setSubsetString("zona = 'ti' AND terrai_nome = 'Manoki'"); g4.addLayer(l)
                l.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': '217,164,0', 'outline_style': 'no'})))
            ctx.append(l)
        it.setLayers([ret] + ctx)
        e = it.extent(); e.scale(0.85); it.setExtent(e)
    elif isinstance(it, QgsLayoutItemScaleBar):
        it.setUnitsPerSegment(5); it.setNumberOfSegments(2); it.update(); sb = it.sizeWithUnits()
        it.attemptMove(QgsLayoutPoint(10 + 190 - sb.width() - 3, 24 + 190 - sb.height() - 3, U))
    elif isinstance(it, QgsLayoutItemLabel):
        t = it.text()
        if t.startswith('Mineração e petróleo'):
            it.setText('Detecção própria com Sentinel-2 comparada ao DETER')
        elif t.startswith('TIs Manoki'):
            it.setText('TI Manoki e entorno de 10 km (MT), de 09/07/2025 a 24/07/2026')
        elif t.startswith('Fontes'):
            it.setText('Fontes dos dados:\nDETER e PRODES: INPE (2026)\nHidrografia: ANA (2017)\n'
                       'Rodovia: DNIT (2026)\nTerras Indígenas: FUNAI (2026)\n'
                       'Imagem: Sentinel-2 L2A, Copernicus/ESA\n(falsa cor, SWIR, NIR e vermelho)\n\n'
                       'Projeção UTM, fuso 21 S\nDatum SIRGAS 2000\nEscala 1:' + f'{escala:,}'.replace(',', '.'))

leg = [i for i in lay.items() if isinstance(i, QgsLayoutItemLegend)][0]
leg.setLinkedMap(mapa)
rt = leg.model().rootGroup(); rt.removeAllChildren()
itens = [('Sede municipal (IBGE)', None), ('Rodovia federal (DNIT)', None), ('Rio (ANA, BHO)', 'Rio principal (ANA, BHO)'),
         ('TIs em análise e entorno de 10 km', None), ('Outras Terras Indígenas (FUNAI)', 'Outras Terras|Indígenas (FUNAI)'),
         ('Desmatamento no DETER (INPE)', 'Desmatamento no|período (DETER, INPE)'),
         ('Perda de vegetação detectada (Sentinel-2)', 'Perda de vegetação|detectada (Sentinel-2)'),
         ('Imagem Sentinel-2 em falsa cor', 'Imagem Sentinel-2|em falsa cor')]
itens = [x for x in itens if x[0] in camadas]
for nome, rot in itens:
    n = rt.addLayer(camadas[nome])
    if rot: n.setCustomProperty('legend/title-label', rot)
for nome in [n for n in ['Sede municipal (IBGE)', 'TIs em análise e entorno de 10 km'] if n in camadas]:
    QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(camadas[nome]), QgsLegendStyle.Hidden)
QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(d2), QgsLegendStyle.Subgroup)
QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(cor), QgsLegendStyle.Subgroup)
leg3 = [i for i in lm.layoutByName(M3).items() if isinstance(i, QgsLayoutItemLegend)][0]
rt.findLayer(camadas['Rio (ANA, BHO)']).setPatchShape(leg3.model().rootGroup().findLayer(de(g3, 'Rio (ANA, BHO)')).patchShape())
for n in rt.findLayers(): leg.model().refreshLayerLegend(n)
P.write()
print('extensão', mapa.extent().toString(0))
print('exportação', QgsLayoutExporter(lay).exportToImage(PREVIA, QgsLayoutExporter.ImageExportSettings()))
