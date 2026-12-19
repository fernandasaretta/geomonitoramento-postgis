"""Mapa 5: parcelas do INCRA na TI Manoki e entorno (molde: layout do mapa 4). Só salva o projeto com o argumento 'salvar'."""
import sys
from qgis.core import *
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
PROJETO, PREVIA = sys.argv[1:3]; SALVAR = 'salvar' in sys.argv[3:]
M3, M4 = 'Mapa 3 - Mineração e petróleo no entorno', 'Mapa 4 - Detecção Sentinel-2 e DETER'
MS = 'Mapa 5 - Parcelas do SIGEF na TI Manoki'
app = QgsApplication([], False); app.initQgis()
P = QgsProject.instance(); assert P.read(PROJETO)
root = P.layerTreeRoot(); g3, g4 = root.findGroup(M3), root.findGroup(M4)
def de(g, nome): return [n.layer() for n in g.findLayers() if n.layer().name() == nome][0]
lm = P.layoutManager()
g = root.findGroup(MS)
if g: [P.removeMapLayer(n.layer().id()) for n in g.findLayers()]; root.removeChildNode(g)
if lm.layoutByName(MS): lm.removeLayout(lm.layoutByName(MS))
g = root.insertGroup(0, MS); cam = {}
def add(l, nome): l.setName(nome); P.addMapLayer(l, False); cam[nome] = l; return l
TI, ROD, RIO = 'TIs em análise e entorno de 10 km', 'Rodovia federal (DNIT)', 'Rio (ANA, BHO)'
for nome in [TI, 'Rótulo das rodovias', ROD, RIO, 'Película fora do entorno']: add(de(g4, nome).clone(), nome)
img = add([n.layer() for n in g3.findLayers() if isinstance(n.layer(), QgsRasterLayer)][0].clone(), 'Imagem Esri World Imagery')

def pg(sql, chave):
    u = QgsDataSourceUri(); u.setConnection('localhost', '5432', 'piloto_geomonitoramento', 'postgres', '')
    u.setDataSource('', f'({sql})', 'geom', '', chave); u.setSrid('31981'); u.setWkbType(QgsWkbTypes.MultiPolygon)
    l = QgsVectorLayer(u.uri(False), 'x', 'postgres'); assert l.isValid(), sql; return l
def cheio(cor, contorno, larg): return QgsFillSymbol.createSimple({'color': cor, 'outline_color': contorno, 'outline_width': str(larg)})

sig = add(pg('SELECT ogc_fid, natureza, geom FROM pressao.sigef_regiao WHERE natureza <> \'Assentamento\'', 'ogc_fid'), 'Parcela no SIGEF (INCRA)')
r = QgsCategorizedSymbolRenderer('natureza', [
    QgsRendererCategory('Assentamento Parcela', cheio('222,110,75,190', '#5c2410', 0.15), 'Lote de|assentamento'),
    QgsRendererCategory('Particular', cheio('190,160,232,170', '#3f2a6b', 0.2), 'Imóvel particular')])
sig.setRenderer(r)

sob = add(pg("SELECT 1 AS id, ST_Multi(ST_CollectionExtract(ST_Union(ST_Intersection(s.geom, a.geom)), 3))::geometry(MultiPolygon,31981) AS geom "
             "FROM base.area_piloto a JOIN pressao.sigef_regiao s ON ST_Intersects(s.geom, a.geom) "
             "WHERE a.terrai_nome = 'Manoki' AND a.zona = 'ti'", 'id'), 'Parcela sobreposta à TI Manoki')
hs = QgsFillSymbol(); hs.deleteSymbolLayer(0)
h = QgsLinePatternFillSymbolLayer(); h.setLineAngle(45); h.setDistance(1.5)
h.setSubSymbol(QgsLineSymbol.createSimple({'line_color': '#000000', 'line_width': '0.3'})); hs.appendSymbolLayer(h)
hs.appendSymbolLayer(QgsSimpleLineSymbolLayer(QColor('#000000'), 0.35))
sob.setRenderer(QgsSingleSymbolRenderer(hs))

ordem = ['Rótulo das rodovias', TI, 'Película fora do entorno', 'Parcela sobreposta à TI Manoki', ROD, RIO, 'Parcela no SIGEF (INCRA)', 'Imagem Esri World Imagery']
for n in ordem: g.addLayer(cam[n])
g.setItemVisibilityChecked(False)

lay = lm.duplicateLayout(lm.layoutByName(M4), MS)
mapa = [i for i in lay.items() if isinstance(i, QgsLayoutItemMap) and i.id() == 'principal'][0]
mapa.setKeepLayerSet(True); mapa.setLayers([cam[n] for n in ordem])
for it in lay.items():
    if isinstance(it, QgsLayoutItemLabel):
        t = it.text()
        if t.startswith('Detecção própria'): it.setText('Imóveis particulares e assentamento no SIGEF')
        elif t.startswith('TI Manoki e entorno'): it.setText('TI Manoki e entorno de 10 km, bacia do Juruena (MT)')
        elif t.startswith('Fontes'):
            it.setText('Fontes dos dados:\nHidrografia: ANA (2017)\nParcelas: INCRA, SIGEF (2026)\nRodovia: DNIT (2026)\n'
                       'Terras Indígenas: FUNAI (2026)\nImagem: Esri World Imagery\n\nProjeção UTM, fuso 21 S\nDatum SIRGAS 2000\nEscala 1:530.000')
print('escala', round(mapa.scale()))
leg = [i for i in lay.items() if isinstance(i, QgsLayoutItemLegend)][0]
leg.setLinkedMap(mapa); patch = leg.model().rootGroup().findLayer(de(g4, RIO)).patchShape()
rt = leg.model().rootGroup(); rt.removeAllChildren()
for nome, rot in [(ROD, None), (RIO, 'Rio principal (ANA, BHO)'), (TI, None),
                  ('Parcela no SIGEF (INCRA)', 'Parcela no SIGEF|(INCRA)'), ('Parcela sobreposta à TI Manoki', 'Parcela sobreposta|à TI Manoki')]:
    n = rt.addLayer(cam[nome])
    if rot: n.setCustomProperty('legend/title-label', rot)
QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(cam[TI]), QgsLegendStyle.Hidden)
QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(sig), QgsLegendStyle.Subgroup)
rt.findLayer(cam[RIO]).setPatchShape(patch)
for n in rt.findLayers(): leg.model().refreshLayerLegend(n)
print('exportação', QgsLayoutExporter(lay).exportToImage(PREVIA, QgsLayoutExporter.ImageExportSettings()))
if SALVAR: print('salvo', P.write())
