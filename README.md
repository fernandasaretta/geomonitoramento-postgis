# Piloto de geomonitoramento territorial em PostGIS

Banco de dados geoespacial em PostgreSQL/PostGIS para monitorar desmatamento e vetores
de pressão em duas Terras Indígenas de Mato Grosso, nos entornos de 10 km e na sub-bacia
que as contém, com dados públicos.

Piloto concluído em dezembro de 2026: banco, consultas, detecção com Sentinel-2 e uma
série de 7 mapas. Estudo independente, feito só com dados públicos, sem trabalho de campo.

## Mapas

![Mapa 1 - Pressão na sub-bacia](mapas/mapa1_pressao_sub_bacia.png)

![Mapa 2 - Uso do solo e conversão](mapas/mapa2_uso_conversao.png)

![Mapa 6 - Alertas e focos de calor](mapas/mapa6_alertas_focos.png)

Série completa:

1. [Pressão na sub-bacia](mapas/mapa1_pressao_sub_bacia.png)
2. [Uso do solo e conversão](mapas/mapa2_uso_conversao.png)
3. [Mineração e petróleo no entorno](mapas/mapa3_mineracao_petroleo.png)
4. [Detecção Sentinel-2 e DETER](mapas/mapa4_deteccao_sentinel2_deter.png)
5. [Parcelas do SIGEF na TI Manoki](mapas/mapa5_sigef_manoki.png)
6. [Alertas e focos de calor](mapas/mapa6_alertas_focos.png)
7. [Densidade de focos de calor](mapas/mapa7_densidade_focos.png)

## O que o banco responde

1. Quanto foi desmatado por ano dentro da TI e numa faixa de 10 km ao redor?
2. Onde estão os alertas mais próximos do limite da TI?
3. Quais alertas ficam perto de estradas, rios, imóveis rurais e processos minerários?
4. Quantos focos de calor por mês, dentro e fora da TI?
5. Na sub-bacia, quanto se desmata por ano e quais vetores de pressão incidem sobre cada TI
   (CAR, mineração, vias, energia)?
6. A detecção própria com Sentinel-2 (NDVI entre duas secas) encontra o mesmo desmatamento que o DETER?
7. Como a chuva mensal (CHIRPS) ajuda a explicar fogo e escolher as imagens?

## Imagens e clima

Sentinel-2 L2A (Earth Search/AWS), Landsat 8 e 9 Coleção 2 e Sentinel-1 RTC (Microsoft
Planetary Computer), recortados para cada TI direto da nuvem; chuva mensal CHIRPS v3.
Óptico na seca, radar na chuva.

## Dados (públicos)

FUNAI (Terras Indígenas), ICMBio/MMA (Unidades de Conservação), PRODES e DETER Amazônia
e Cerrado (INPE), BDQueimadas (INPE), SICAR, SIGMINE/ANM, ANA (BHO, hidrografia e ottobacias),
SIGEF/INCRA (parcelas certificadas), EPE com dados ANEEL e ANP (energia e petróleo), DNIT (rodovias), OpenStreetMap e
MapBiomas (cobertura e uso do solo, Coleção 11, 2015 e 2025).
Os dados não ficam no repositório; os scripts baixam e carregam.

## Estrutura

- `sql/`: criação do banco, esquemas, índices e consultas
- `scripts/`: download e carga dos dados (Python e PowerShell)
- `mapas/`: série de 7 mapas em PNG

## Ferramentas

PostgreSQL 17, PostGIS 3.6, QGIS, Python.

## Autora

Fernanda Saretta, geógrafa.

## Direitos

© 2026 Fernanda Saretta. Todos os direitos reservados.
O código está público para consulta, como portfólio. Uso, cópia ou adaptação
dependem de autorização da autora.
