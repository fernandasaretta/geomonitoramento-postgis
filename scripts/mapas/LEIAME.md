# Scripts dos mapas do piloto

Montam os mapas no projeto do QGIS por fora, sem abrir o programa. Dependem do projeto
(.qgz) e do banco, que não estão no repositório. Os ajustes finos de rótulo, cor e posição
também ficam fora, por isso os scripts mostram o método, mas não refazem os mapas idênticos.

Rodar com o Python do QGIS, com o projeto fechado:

    python-qgis.bat scripts\mapas\<script>.py <argumentos>

- montar_mapa2.py a montar_mapa7.py: montam o grupo de camadas e o layout de cada mapa.
- layout_mapa3.py: formato quadrado do mapa 3, usado como molde nos mapas 4 a 6.
- rotulos_processos.py: rótulos dos processos minerários do mapa 3.
- fundo_mapa4.py: baixa o fundo Sentinel-2 do mapa 4, na mesma data da detecção.
- confere_legenda.py: confere se cada item da legenda aparece no mapa.
- exportar_todos.py: exporta todos os mapas em PNG e PDF.

O mapa 7 usa a densidade calculada por scripts/kernel_focos.py.
Antes de rodar, fazer uma cópia do .qgz.
