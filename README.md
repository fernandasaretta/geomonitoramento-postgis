# Piloto de geomonitoramento territorial em PostGIS

Banco de dados geoespacial em PostgreSQL/PostGIS para monitorar desmatamento e vetores
de pressão em duas Terras Indígenas de Mato Grosso, nos entornos de 10 km e na sub-bacia
que as contém, com dados públicos.

> **Em construção.** O banco, as consultas e os mapas estão sendo ampliados
> (dezembro de 2026). Algumas bases ainda vão entrar.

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
EPE com dados ANEEL e ANP (energia e petróleo), DNIT (rodovias) e OpenStreetMap.
A entrar: MapBiomas e SIGEF/INCRA.
Os dados não ficam no repositório; os scripts baixam e carregam.

## Estrutura

- `sql/`: criação do banco, esquemas, índices e consultas
- `scripts/`: download e carga dos dados (Python e PowerShell)
- `mapas/`: mapas e figuras de resultado

## Ferramentas

PostgreSQL 17, PostGIS 3.6, QGIS, Python.

## Autora

Fernanda Saretta, geógrafa.

## Direitos

© 2026 Fernanda Saretta. Todos os direitos reservados.
O código está público para consulta, como portfólio. Uso, cópia ou adaptação
dependem de autorização da autora.
