"""Mapa 6: alertas do DETER e focos de calor de 2024 e 2025 nas TIs Manoki e Menkü e entorno, com as vias (molde: layout do mapa 3).
Só salva o projeto com o argumento 'salvar'."""
import sys
from qgis.core import *
from qgis.PyQt.QtGui import QColor
PROJETO, PREVIA = sys.argv[1:3]; SALVAR = 'salvar' in sys.argv[3:]
M3, M6 = 'Mapa 3 - Mineração e petróleo no entorno', 'Mapa 6 - Alertas e focos de calor'
app = QgsApplication([], False); app.initQgis()
P = QgsProject.instance(); assert P.read(PROJETO)
root = P.layerTreeRoot(); g3 = root.findGroup(M3); lm = P.layoutManager()
def de(nome): return [n.layer() for n in g3.findLayers() if n.layer().name() == nome][0]
g = root.findGroup(M6)
if g: [P.removeMapLayer(n.layer().id()) for n in g.findLayers()]; root.removeChildNode(g)
if lm.layoutByName(M6): lm.removeLayout(lm.layoutByName(M6))
g = root.insertGroup(0, M6); cam = {}
def add(l, nome): l.setName(nome); P.addMapLayer(l, False); cam[nome] = l; return l
TI, ROD, RIO, SED, OUT = ('TIs em análise e entorno de 10 km', 'Rodovia federal (DNIT)', 'Rio (ANA, BHO)',
                          'Sede municipal (IBGE)', 'Outras Terras Indígenas (FUNAI)')
IMG = 'Imagem de satélite (Esri)'
for nome in ['Rótulo das rodovias', SED, TI, 'Película fora do entorno', ROD, RIO, OUT, IMG]: add(de(nome).clone(), nome)
cam[IMG].setOpacity(0.5)  # imagem clareada, para as vias e os alertas aparecerem

def pg(sql, chave, tipo):
    u = QgsDataSourceUri(); u.setConnection('localhost', '5432', 'piloto_geomonitoramento', 'postgres', '')
    u.setDataSource('', f'({sql})', 'geom', '', chave); u.setSrid('31981'); u.setWkbType(tipo)
    l = QgsVectorLayer(u.uri(False), 'x', 'postgres'); assert l.isValid(), sql; return l

via = add(pg("SELECT fid, highway, geom FROM pressao.vias_osm WHERE highway IN ('primary','secondary','tertiary','unclassified','track')",
             'fid', QgsWkbTypes.MultiLineString), 'Via local (OpenStreetMap)')
via.setRenderer(QgsSingleSymbolRenderer(QgsLineSymbol.createSimple({'line_color': '#4d4d4d', 'line_width': '0.25'})))

al = add(pg("SELECT id, grupo, view_date, area_ha, geom FROM analise.alertas_piloto WHERE view_date BETWEEN '2024-01-01' AND '2025-12-31' "
            # cicatriz de queimada fora: só 2 alertas (51,08 ha), invisíveis nesta escala
            "AND grupo <> 'cicatriz_queimada'",
            'id', QgsWkbTypes.MultiPolygon), 'Alerta do DETER (INPE)')
def s(cor): return QgsFillSymbol.createSimple({'color': cor, 'outline_color': cor, 'outline_width': '0.5'})
al.setRenderer(QgsCategorizedSymbolRenderer('grupo', [
    QgsRendererCategory('desmatamento', s('#ffe600'), 'Desmatamento'),
    QgsRendererCategory('degradacao_corte_seletivo', s('#8e44ad'), 'Degradação e|corte seletivo')]))

fo = add(pg("SELECT f.ogc_fid, f.data_pas, f.geom FROM monitoramento.focos_regiao f WHERE EXISTS "
            "(SELECT 1 FROM base.area_piloto a WHERE ST_Intersects(a.geom, f.geom))", 'ogc_fid', QgsWkbTypes.Point), 'Foco de calor (INPE)')
fo.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple(
    {'name': 'circle', 'color': '#ff1a1a', 'outline_color': '#ffffff', 'outline_width': '0.2', 'size': '1.6'})))
print('alertas', al.featureCount(), 'focos', fo.featureCount())

ordem = ['Rótulo das rodovias', SED, 'Foco de calor (INPE)', TI, 'Película fora do entorno', 'Alerta do DETER (INPE)', ROD,
         'Via local (OpenStreetMap)', RIO, OUT, IMG]
for n in ordem: g.addLayer(cam[n])
g.setItemVisibilityChecked(False)

lay = lm.duplicateLayout(lm.layoutByName(M3), M6)
mapa = [i for i in lay.items() if isinstance(i, QgsLayoutItemMap) and i.id() == 'principal'][0]
mapa.setKeepLayerSet(True); mapa.setLayers([cam[n] for n in ordem])
for it in lay.items():
    if isinstance(it, QgsLayoutItemLabel):
        t = it.text()
        if t.startswith('Mineração e petróleo'): it.setText('Alertas do DETER e focos de calor, 2024 e 2025')
        elif t.startswith('Fontes'):
            it.setText('Fontes dos dados:\nAlertas: DETER, INPE (2026)\nFocos: INPE (2026)\n'
                       'Hidrografia: ANA (2017)\nLocalidades: IBGE (2022)\nRodovia: DNIT (2026)\nTerras Indígenas: FUNAI (2026)\n'
                       'Vias locais: OSM (2026)\nImagem: Esri World Imagery\n\n'
                       'Projeção UTM, fuso 21 S\nDatum SIRGAS 2000\nEscala 1:860.000')
leg = [i for i in lay.items() if isinstance(i, QgsLayoutItemLegend)][0]
leg.setLinkedMap(mapa); rt = leg.model().rootGroup()
patch = rt.findLayer(de(RIO)).patchShape(); rt.removeAllChildren()
for nome, rot in [('Foco de calor (INPE)', None), (SED, None), (ROD, None), ('Via local (OpenStreetMap)', None), (RIO, 'Rio principal (ANA, BHO)'), (TI, None),
                  (OUT, 'Outras Terras|Indígenas (FUNAI)'), ('Alerta do DETER (INPE)', None)]:
    n = rt.addLayer(cam[nome])
    if rot: n.setCustomProperty('legend/title-label', rot)
QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(cam[TI]), QgsLegendStyle.Hidden)
QgsLegendRenderer.setNodeLegendStyle(rt.findLayer(al), QgsLegendStyle.Subgroup)
rt.findLayer(cam[RIO]).setPatchShape(patch)
for n in rt.findLayers(): leg.model().refreshLayerLegend(n)
print('exportação', QgsLayoutExporter(lay).exportToImage(PREVIA, QgsLayoutExporter.ImageExportSettings()))
if SALVAR: print('salvo', P.write())
