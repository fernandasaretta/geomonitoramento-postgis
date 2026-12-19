"""Exporta todos os mapas do projeto em PNG e PDF. Uso: python-qgis.bat exportar_todos.py <projeto.qgz> <pasta de saída>. Não altera o projeto."""
import os, sys
from qgis.core import *
app = QgsApplication([], False); app.initQgis()
P = QgsProject.instance(); assert P.read(sys.argv[1]); os.makedirs(sys.argv[2], exist_ok=True)
ruins = [l.name() for l in P.mapLayers().values() if not l.isValid()]
mem = [l.name() for l in P.mapLayers().values() if l.providerType() == 'memory']
print('XX camadas', len(P.mapLayers()), 'inválidas', ruins, 'temporárias', mem)
for lay in sorted(P.layoutManager().printLayouts(), key=lambda l: l.name()):
    base = os.path.join(sys.argv[2], lay.name()); e = QgsLayoutExporter(lay)
    print('XX', lay.name(), e.exportToImage(base + '.png', QgsLayoutExporter.ImageExportSettings()), e.exportToPdf(base + '.pdf', QgsLayoutExporter.PdfExportSettings()))
