import sys
from qgis.core import *
from qgis.PyQt.QtGui import QColor, QFont
from qgis.PyQt.QtCore import QVariant
PROJETO, SAIDA, GPKG = sys.argv[1], sys.argv[2], sys.argv[3]
app = QgsApplication([], False); app.initQgis()
P = QgsProject.instance(); assert P.read(PROJETO)
M3 = 'Mapa 3 - Mineração e petróleo no entorno'
g3 = P.layerTreeRoot().findGroup(M3)
lo = P.layoutManager().layoutByName(M3)
mapa = [i for i in lo.items() if isinstance(i, QgsLayoutItemMap) and i.id() == 'principal'][0]
uri = QgsDataSourceUri(); uri.setConnection('localhost', '5432', 'piloto_geomonitoramento', 'postgres', '')
sql = ("(select row_number() over () as id, m.processo, m.fase, "
       "st_pointonsurface(st_intersection(m.geom, z.geom))::geometry(Point,31981) as geom "
       "from pressao.sigmine_regiao m join analise.zonas_focos z on st_intersects(m.geom, z.geom) "
       "where z.zona = 'entorno_10km')")
uri.setDataSource('', sql, 'geom', '', 'id')
src = QgsVectorLayer(uri.uri(False), 'src', 'postgres'); assert src.isValid(), src.error().summary()
mem = QgsVectorLayer('Point?crs=EPSG:31981&field=processo:string&field=fase:string', 'rot', 'memory')
fs = []
for f in src.getFeatures():
    n = QgsFeature(mem.fields()); n.setGeometry(f.geometry())
    n['processo'] = f['processo']; n['fase'] = f['fase'].capitalize(); fs.append(n)
mem.dataProvider().addFeatures(fs); print('processos', len(fs))
o = QgsVectorFileWriter.SaveVectorOptions(); o.driverName = 'GPKG'; o.layerName = 'rotulos_processos'
print(QgsVectorFileWriter.writeAsVectorFormatV3(mem, GPKG, P.transformContext(), o)[0])
for l in list(P.mapLayers().values()):
    if l.name() == 'Rótulo dos processos no entorno': P.removeMapLayer(l.id())
rot = QgsVectorLayer(GPKG + '|layername=rotulos_processos', 'Rótulo dos processos no entorno', 'ogr')
rot.setRenderer(QgsSingleSymbolRenderer(QgsMarkerSymbol.createSimple({'name': 'circle', 'size': '1.2', 'color': '0,0,0', 'outline_style': 'no'})))
pl = QgsPalLayerSettings()
pl.fieldName = "processo || '\n' || fase"; pl.isExpression = True
fmt = QgsTextFormat(); fmt.setFont(QFont('Arial')); fmt.setSize(6.5); fmt.setColor(QColor('black'))
bg = QgsTextBackgroundSettings(); bg.setEnabled(True); bg.setFillColor(QColor(255, 255, 255, 235))
bg.setStrokeColor(QColor('#555555')); bg.setStrokeWidth(0.2)
bg.setSize(QgsPointXY(0.8, 0.5) if False else __import__('qgis.PyQt.QtCore', fromlist=['QSizeF']).QSizeF(0.8, 0.5)); bg.setSizeType(QgsTextBackgroundSettings.SizeBuffer)
fmt.setBackground(bg); pl.setFormat(fmt)
pl.placement = QgsPalLayerSettings.OrderedPositionsAroundPoint
pl.dist = 9; pl.distUnits = QgsUnitTypes.RenderMillimeters
pl.displayAll = True
co = QgsSimpleLineCallout(); co.setEnabled(True)
co.setLineSymbol(QgsLineSymbol.createSimple({'line_color': '0,0,0', 'line_width': '0.3'}))
co.setAnchorPoint(QgsCallout.PointOnExterior)
pl.setCallout(co)
rot.setLabeling(QgsVectorLayerSimpleLabeling(pl)); rot.setLabelsEnabled(True)
P.addMapLayer(rot, False); g3.insertLayer(0, rot)
mapa.setLayers([rot] + [l for l in mapa.layers() if l.name() != 'Rótulo dos processos no entorno'])
P.write()
print(QgsLayoutExporter(lo).exportToImage(SAIDA, QgsLayoutExporter.ImageExportSettings()))
