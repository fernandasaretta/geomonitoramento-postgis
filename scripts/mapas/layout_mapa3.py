"""Mapa 3 em formato quadrado: mapa na largura da folha e faixa inferior com localização, legenda e fontes."""
import sys
from qgis.core import *
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QFont

PROJETO, PREVIA = sys.argv[1], sys.argv[2]
M3 = 'Mapa 3 - Mineração e petróleo no entorno'
app = QgsApplication([], False); app.initQgis()
P = QgsProject.instance(); assert P.read(PROJETO)
lay = P.layoutManager().layoutByName(M3)
U = QgsUnitTypes.LayoutMillimeters
def put(it, x, y, w=None, h=None):
    it.attemptMove(QgsLayoutPoint(x, y, U))
    if w is not None: it.attemptResize(QgsLayoutSize(w, h, U))
def fmt(size, bold=False):
    t = QgsTextFormat(); f = QFont('Arial'); f.setBold(bold); t.setFont(f); t.setSize(size); t.setColor(QColor('black')); return t

# geometria da página
MX, MY, MW, MH = 10, 24, 190, 190          # mapa principal
FY = MY + MH + 7                             # topo da faixa inferior
FH = 286 - FY                                # altura da faixa
LOCW, LEGX, LEGW = 46, 59, 91
FONX = LEGX + LEGW + 4; FONW = 200 - FONX

mapa = [i for i in lay.items() if isinstance(i, QgsLayoutItemMap) and i.id() == 'principal'][0]
inset = [i for i in lay.items() if isinstance(i, QgsLayoutItemMap) and i.id() != 'principal'][0]
escala = 790000
tr = QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:4674'), mapa.crs(), P)
c = tr.transform(QgsPointXY(-57.975, -12.58))
put(mapa, MX, MY, MW, MH)
w = MW / 1000 * escala; h = MH / 1000 * escala
mapa.setExtent(QgsRectangle(c.x() - w / 2, c.y() - h / 2, c.x() + w / 2, c.y() + h / 2)); mapa.setScale(escala)
ext = mapa.extent()

for it in lay.items():
    if isinstance(it, QgsLayoutItemPicture):
        put(it, MX + MW - 22, MY + 2, 20, 20)
    elif isinstance(it, QgsLayoutItemScaleBar):
        it.setUnitsPerSegment(10); it.setNumberOfSegments(2)
        it.update(); sb = it.sizeWithUnits()
        put(it, MX + 3, MY + MH - sb.height() - 3)
    elif isinstance(it, QgsLayoutItemLabel):
        t = it.text()
        if t.startswith('Área do mapa'):
            it.setHAlign(Qt.AlignHCenter); it.setTextFormat(fmt(8)); put(it, MX, FY + FH - 6, LOCW, 5)
        elif t.startswith('Fontes'):
            it.setText('Fontes dos dados:\nMineração: ANM (2026)\nPetróleo e gás: ANP (2026)\nTerras Indígenas: FUNAI (2026)\n'
                       'Rodovia: DNIT (2026)\nLocalidades: IBGE (2022)\nHidrografia: ANA (2017)\n'
                       'Imagem: Esri World Imagery\n\nProjeção UTM, fuso 21 S\nDatum SIRGAS 2000\nEscala 1:790.000')
            it.setTextFormat(fmt(7.5)); put(it, FONX + 2.5, FY + 2.5, FONW - 5, FH - 19)
        elif t.startswith('Elaboração'):
            it.setTextFormat(fmt(7.5, True)); put(it, FONX + 1, FY + FH - 14, FONW - 2, 12)
    elif isinstance(it, QgsLayoutItemShape) and it.id() == 'caixa_fontes':
        put(it, FONX, FY, FONW, FH)
put(inset, MX, FY, LOCW, FH - 8)

# retângulo da área do mapa no mapa de localização
ret = [l for l in P.mapLayers().values() if l.name() == 'Área do mapa 3'][0]
ret.dataProvider().truncate()
ft = QgsFeature(); ft.setGeometry(QgsGeometry.fromRect(ext)); ret.dataProvider().addFeatures([ft]); ret.updateExtents()

# legenda em duas colunas
leg = [i for i in lay.items() if isinstance(i, QgsLayoutItemLegend)][0]
leg.setColumnCount(2); leg.setSplitLayer(False); leg.setEqualColumnWidth(True)
leg.setTitle('Legenda')
leg.rstyle(QgsLegendStyle.Title).setTextFormat(fmt(10, True))
leg.rstyle(QgsLegendStyle.Subgroup).setTextFormat(fmt(8.5))
leg.rstyle(QgsLegendStyle.SymbolLabel).setTextFormat(fmt(8.5))
leg.rstyle(QgsLegendStyle.Symbol).setMargin(QgsLegendStyle.Top, 1.4)
leg.setSymbolWidth(7); leg.setSymbolHeight(4); leg.setColumnSpace(3)
rt = leg.model().rootGroup()
for n in rt.findLayers():
    nm = n.layer().name()
    if nm.startswith('Bloco'): n.setCustomProperty('legend/title-label', 'Bloco de petróleo e gás|em estudo (ANP)')
    if nm.startswith('Processo'): n.setCustomProperty('legend/title-label', 'Processo minerário|por substância (ANM)')
    leg.model().refreshLayerLegend(n)
leg.setResizeToContents(False); put(leg, LEGX, FY, LEGW, FH)
P.write()
print('extensão', ext.toString(0))
print('exportação', QgsLayoutExporter(lay).exportToImage(PREVIA, QgsLayoutExporter.ImageExportSettings()))
