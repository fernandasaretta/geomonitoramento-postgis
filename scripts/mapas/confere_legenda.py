"""Confere, em cada mapa, se todo item da legenda tem feição visível no quadro (e quanto fica fora da película branca)."""
import sys
from qgis.core import *
app = QgsApplication([], False); app.initQgis()
P = QgsProject.instance(); P.read(sys.argv[1])
for lay in sorted(P.layoutManager().printLayouts(), key=lambda l: l.name()):
    mp = [i for i in lay.items() if isinstance(i, QgsLayoutItemMap) and i.scale() < 5e6]
    mp = max(mp, key=lambda i: i.rect().width()); ext = mp.extent(); crs = mp.crs(); ids = {l.id() for l in mp.layers()}
    esc = mp.scale(); pel = None
    for l in mp.layers():
        if l.name().lower().startswith(('película', 'máscara', 'mascara')):
            tr = QgsCoordinateTransform(l.crs(), crs, P); gs = []
            for f in l.getFeatures():
                x = f.geometry(); x.transform(tr); gs.append(x)
            pel = QgsGeometry.unaryUnion(gs)
    print('##', lay.name(), round(esc), 'pelicula' if pel else 'sem pelicula', [l.name() for l in mp.layers()])
    leg = [i for i in lay.items() if isinstance(i, QgsLayoutItemLegend)][0]
    for n in leg.model().rootGroup().findLayers():
        l = n.layer()
        if l is None: print('>> camada perdida', n.name()); continue
        noMapa = l.id() in ids
        itens = [x.data(0) for x in leg.model().layerLegendNodes(n)]
        if isinstance(l, QgsRasterLayer): print('>>', l.name(), 'RASTER', noMapa, itens); continue
        tr = QgsCoordinateTransform(l.crs(), crs, P); req = QgsFeatureRequest().setFilterRect(tr.transformBoundingBox(ext, QgsCoordinateTransform.ReverseTransform))
        r = l.renderer().clone(); ctx = QgsRenderContext.fromMapSettings(mp.mapSettings(ext, mp.rect().size(), 96, False)); ctx.expressionContext().appendScope(QgsExpressionContextUtils.layerScope(l))
        r.startRender(ctx, l.fields()); cont = {}; q = QgsGeometry.fromRect(ext)
        for f in l.getFeatures(req):
            ctx.expressionContext().setFeature(f); ks = r.legendKeysForFeature(f, ctx)
            g = f.geometry(); g.transform(tr); g = g.intersection(q)
            if g.isEmpty(): continue
            med = (lambda x: x.area() / 1e4 if x.type() == 2 else x.length() / 1e3 if x.type() == 1 else 1)
            fora = g.difference(pel) if pel else g
            for k in ks:
                c = cont.setdefault(k, [0, 0, 0]); c[0] += 1; c[1] += med(g); c[2] += 0 if fora.isEmpty() else med(fora)
        r.stopRender(ctx)
        for it in r.legendSymbolItems():
            c = cont.get(it.ruleKey(), [0, 0, 0]); print('>>', l.name(), '|', it.label(), '| no mapa' if noMapa else '| FORA DO MAPA', c[0], 'feicoes', round(c[1], 1), 'sem pelicula', round(c[2], 1))
        print('     itens:', itens)
