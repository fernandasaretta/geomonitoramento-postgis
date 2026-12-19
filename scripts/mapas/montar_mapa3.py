"""Mapa 3: mineração e petróleo no entorno das TIs, zoom nas TIs, imagem de satélite de fundo."""
import sys
from qgis.core import *
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont

PROJETO, PREVIA = sys.argv[1], sys.argv[2]
M1, M3 = 'Mapa 1 - Pressão na sub-bacia', 'Mapa 3 - Mineração e petróleo no entorno'
BASE = "dbname='piloto_geomonitoramento' host=localhost port=5432 user='postgres' sslmode=disable"
app = QgsApplication([], False); app.initQgis()
P = QgsProject.instance(); assert P.read(PROJETO)
root = P.layerTreeRoot(); g1 = root.findGroup(M1)
def de(grupo, nome): return [n.layer() for n in grupo.findLayers() if n.layer().name() == nome][0]
def tf(size, color='#000000', bold=False, buf=1.0, bufcolor='white'):
    t = QgsTextFormat(); f = QFont('Arial'); f.setBold(bold); t.setFont(f); t.setSize(size); t.setColor(QColor(color))
    b = QgsTextBufferSettings(); b.setEnabled(buf > 0); b.setSize(buf); b.setColor(QColor(bufcolor)); t.setBuffer(b); return t
def halo(cor, largura, tracejado=False, fill=None):
    s = QgsFillSymbol()
    h = QgsSimpleLineSymbolLayer(QColor('white'), largura + 0.8); s.changeSymbolLayer(0, h)
    if fill:
        f = QgsSimpleFillSymbolLayer(QColor(fill), Qt.SolidPattern, QColor(0, 0, 0, 0), Qt.NoPen); s.appendSymbolLayer(f)
    l = QgsSimpleLineSymbolLayer(QColor(cor), largura)
    if tracejado: l.setPenStyle(Qt.DashLine)
    s.appendSymbolLayer(l); return s

g3 = root.findGroup(M3)
if g3: [P.removeMapLayer(n.layer().id()) for n in g3.findLayers()]; root.removeChildNode(g3)
g3 = root.insertGroup(0, M3)
camadas = []
def add(lyr, nome=None):
    if nome: lyr.setName(nome)
    P.addMapLayer(lyr, False); camadas.append(lyr); return lyr

# referência copiada do mapa 1
for nome in ['Rótulo das rodovias', 'Sede municipal (IBGE)']:
    add(de(g1, nome).clone(), nome)
add(de(g1, 'Rodovia federal (DNIT)').clone(), 'Rodovia federal (DNIT)')

# TIs em análise com halo
tis = add(de(g1, 'TIs em análise e entorno de 10 km').clone(), 'TIs em análise e entorno de 10 km')
r = tis.renderer()
for i, c in enumerate(r.categories()):
    r.updateCategorySymbol(i, halo('#d94801', 1.0, False) if c.value() == 'ti' else halo('#d94801', 0.6, True))
lab = tis.labeling().settings(); lab.setFormat(tf(10, '#a63603', True, 1.2)); tis.setLabeling(QgsVectorLayerSimpleLabeling(lab))

# rios principais com nome
rio = add(de(g1, 'Rio (ANA, BHO)').clone(), 'Rio (ANA, BHO)')
rio.setSubsetString('"nustrahler" >= 4')
rio.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({'color': '#9ecae1', 'width': '0.4'})))
rl = rio.labeling().settings(); rl.setFormat(tf(7.5, '#08306b', False, 0.8)); f = rl.format().font(); f.setItalic(True)
t = rl.format(); t.setFont(f); rl.setFormat(t); rio.setLabeling(QgsVectorLayerSimpleLabeling(rl))

# limite das bacias em branco sobre a imagem
bac = add(de(g1, 'Limite das bacias Papagaio e Sangue (ANA)').clone(), 'Limite das bacias Papagaio e Sangue (ANA)')
bs = QgsFillSymbol.createSimple({'color': '0,0,0,0', 'outline_color': '#c6dbef', 'outline_width': '0.7'})
bac.setRenderer(QgsSingleSymbolRenderer(bs)); bac.setLabelsEnabled(False)

# processos minerários por substância
uri = QgsDataSourceUri(BASE); uri.setDataSource('pressao', 'sigmine_regiao', 'geom', '', 'ogc_fid')
min_ = add(QgsVectorLayer(uri.uri(False), 'Processo minerário por substância (ANM)', 'postgres'))
expr = ("CASE WHEN \"subs\" ILIKE '%OURO%' THEN 'Ouro' WHEN \"subs\" ILIKE '%MANGAN%' THEN 'Manganês' "
        "WHEN \"subs\" IN ('CASCALHO','AREIA','ARGILA','QUARTZITO') THEN 'Cascalho, areia e argila' ELSE 'Outras substâncias' END")
cores = [('Ouro', '#ffe600'), ('Manganês', '#f39200'), ('Cascalho, areia e argila', '#bdbdbd'), ('Outras substâncias', '#d16ed8')]
min_.setRenderer(QgsCategorizedSymbolRenderer(expr, [
    QgsRendererCategory(v, QgsFillSymbol.createSimple({'color': c, 'outline_color': '#000000', 'outline_width': '0.25'}), v) for v, c in cores]))

# blocos ANP
anp = add(de(g1, 'Bloco de petróleo e gás em estudo para leilão (ANP)').clone(), 'Bloco de petróleo e gás em estudo para leilão (ANP)')
anp.setSubsetString('')
s = QgsFillSymbol()
hach = QgsLinePatternFillSymbolLayer(); hach.setLineAngle(45); hach.setDistance(2.2)
hach.setSubSymbol(QgsLineSymbol.createSimple({'color': '#ffffff', 'width': '0.35'}))
s.changeSymbolLayer(0, hach)
s.appendSymbolLayer(QgsSimpleLineSymbolLayer(QColor('#ffffff'), 0.9))
ln = QgsSimpleLineSymbolLayer(QColor('#7f2704'), 0.6); ln.setPenStyle(Qt.DashLine); s.appendSymbolLayer(ln)
anp.setRenderer(QgsSingleSymbolRenderer(s))
al = anp.labeling().settings(); al.setFormat(tf(8.5, '#7f2704', True, 1.0)); anp.setLabeling(QgsVectorLayerSimpleLabeling(al))

# outras TIs
out = add(de(g1, 'Outras Terras Indígenas (FUNAI)').clone(), 'Outras Terras Indígenas (FUNAI)')
out.setRenderer(QgsSingleSymbolRenderer(halo('#41ab5d', 0.6)))
ol = out.labeling().settings(); ol.setFormat(tf(8, '#00441b', False, 1.0)); out.setLabeling(QgsVectorLayerSimpleLabeling(ol))

# imagem de satélite
sat = [l for l in P.mapLayers().values() if l.name() == 'Imagem de satélite (Esri)'][0]
sat3 = add(sat.clone(), 'Imagem de satélite (Esri)')

ordem = ['Rótulo das rodovias', 'Sede municipal (IBGE)', 'TIs em análise e entorno de 10 km', 'Rodovia federal (DNIT)',
         'Rio (ANA, BHO)', 'Processo minerário por substância (ANM)',
         'Bloco de petróleo e gás em estudo para leilão (ANP)', 'Outras Terras Indígenas (FUNAI)', 'Imagem de satélite (Esri)']
porn = {l.name(): l for l in camadas}
for nome in ordem: g3.addLayer(porn[nome])
g3.setItemVisibilityChecked(False)

# layout copiado do mapa 1
lm = P.layoutManager()
if lm.layoutByName(M3): lm.removeLayout(lm.layoutByName(M3))
lay = lm.duplicateLayout(lm.layoutByName(M1), M3)
mapa = [i for i in lay.items() if isinstance(i, QgsLayoutItemMap) and i.id() == 'principal'][0]
mapa.setKeepLayerSet(True); mapa.setLayers([porn[n] for n in ordem])
tr = QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:4674'), mapa.crs(), P)
c = tr.transform(QgsPointXY(-57.93, -12.55))
escala = 1100000
w = 122 / 1000 * escala; h = 262 / 1000 * escala
mapa.setExtent(QgsRectangle(c.x() - w / 2, c.y() - h / 2, c.x() + w / 2, c.y() + h / 2)); mapa.setScale(escala)
mapa.grid().setIntervalX(0.25); mapa.grid().setIntervalY(0.25)
for it in lay.items():
    if isinstance(it, QgsLayoutItemScaleBar):
        it.setUnitsPerSegment(10); it.setNumberOfSegments(2); it.setNumberOfSegmentsLeft(0); it.setBackgroundEnabled(True); it.setBackgroundColor(QColor(255, 255, 255, 220)); it.update()
        pos = it.positionWithUnits(); it.attemptMove(QgsLayoutPoint(pos.x(), pos.y() - 4, pos.units()))
    if isinstance(it, QgsLayoutItemPicture):
        it.setBackgroundEnabled(True); it.setBackgroundColor(QColor(255, 255, 255, 200))
    if isinstance(it, QgsLayoutItemLabel):
        t = it.text()
        if t.startswith('Vetores de pressão'):
            it.setText('Mineração e petróleo no entorno das Terras Indígenas')
        elif t.startswith('Terras Indígenas Manoki'):
            it.setText('TIs Manoki e Menkü e entorno de 10 km, bacia do Juruena (MT)')
        elif t.startswith('Sub-bacia'):
            it.setText('Área do mapa em vermelho')
        elif t.startswith('Fontes'):
            it.setText('Fontes dos dados:\nProcessos minerários: ANM (2026)\nBlocos de petróleo e gás: ANP (2026)\n'
                       'Terras Indígenas: FUNAI (2026)\nRodovia federal: DNIT, SNV (2026)\nLocalidades: IBGE (2022)\n'
                       'Hidrografia: ANA, BHO (2017)\nImagem: Esri World Imagery\n\n'
                       'Projeção UTM, fuso 21 S\nDatum SIRGAS 2000\nEscala 1:' + f'{escala:,}'.replace(',', '.'))
# localização: retângulo da área do mapa no lugar da sub-bacia
ret = QgsVectorLayer('Polygon?crs=EPSG:31981', 'Área do mapa 3', 'memory')
ft = QgsFeature(); ft.setGeometry(QgsGeometry.fromRect(mapa.extent())); ret.dataProvider().addFeatures([ft])
ret.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple({'color': '0,0,0,0', 'outline_color': '#e31a1c', 'outline_width': '0.6'})))
P.addMapLayer(ret, False); g3.addLayer(ret)
for it in lay.items():
    if isinstance(it, QgsLayoutItemMap) and it.id() != 'principal':
        ls = [l for l in it.layers() if 'Sub-bacia' not in l.name()]
        it.setLayers([ret] + ls)

leg = [i for i in lay.items() if isinstance(i, QgsLayoutItemLegend)][0]
leg.setLinkedMap(mapa)
rt = leg.model().rootGroup(); rt.removeAllChildren()
itens = [('Sede municipal (IBGE)', 'Sede municipal (IBGE)'), ('Rodovia federal (DNIT)', 'Rodovia federal (DNIT)'),
         ('Rio (ANA, BHO)', 'Rio principal (ANA, BHO)'),
         ('TIs em análise e entorno de 10 km', None), ('Outras Terras Indígenas (FUNAI)', 'Outras Terras|Indígenas (FUNAI)'),
         ('Bloco de petróleo e gás em estudo para leilão (ANP)', 'Bloco de petróleo e gás|em estudo para leilão (ANP)'),
         ('Processo minerário por substância (ANM)', 'Processo minerário|por substância (ANM)')]
for nome, rot in itens:
    n = rt.addLayer(porn[nome])
    if rot: n.setCustomProperty('legend/title-label', rot)
for nome in ['Sede municipal (IBGE)', 'TIs em análise e entorno de 10 km']:
    QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(porn[nome]), QgsLegendStyle.Hidden)
QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(min_), QgsLegendStyle.Subgroup)
pm1 = [i for i in lm.layoutByName(M1).items() if isinstance(i, QgsLayoutItemLegend)][0]
rt.findLayer(rio).setPatchShape(pm1.model().rootGroup().findLayer(de(g1, 'Rio (ANA, BHO)')).patchShape())
for n in rt.findLayers(): leg.model().refreshLayerLegend(n)
HLEG = float(sys.argv[3])
leg.setResizeToContents(False); leg.attemptResize(QgsLayoutSize(63, HLEG, QgsUnitTypes.LayoutMillimeters))
topo = 89 + HLEG + 4; alt = 286 - topo
for it in lay.items():
    if isinstance(it, QgsLayoutItemShape) and it.id() == 'caixa_fontes':
        it.attemptMove(QgsLayoutPoint(137, topo, QgsUnitTypes.LayoutMillimeters)); it.attemptResize(QgsLayoutSize(63, alt, QgsUnitTypes.LayoutMillimeters))
    elif isinstance(it, QgsLayoutItemLabel) and it.text().startswith('Fontes'):
        it.attemptMove(QgsLayoutPoint(140, topo + 2.5, QgsUnitTypes.LayoutMillimeters)); it.attemptResize(QgsLayoutSize(57, alt - 16, QgsUnitTypes.LayoutMillimeters))
P.write()
print('exportação', QgsLayoutExporter(lay).exportToImage(PREVIA, QgsLayoutExporter.ImageExportSettings()))
