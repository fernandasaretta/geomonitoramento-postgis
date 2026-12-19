-- Uso e cobertura do solo (MapBiomas Coleção 11, 30 m) em 2015 e 2025, na sub-bacia e nas zonas do piloto.
-- Base: monitoramento.mapbiomas_cobertura, carregada por scripts/carregar_mapbiomas.ps1
-- (reprojetada para EPSG:31981, pixel de 30 m = 0,09 ha).
-- 2015 a 2025 corresponde aos anos PRODES 2016 a 2025 (ago/2015 a jul/2025), o que permite comparar
-- a conversão de floresta no MapBiomas com o desmatamento PRODES do mesmo período.
-- Zonas: as duas bacias e a sub-bacia inteira (base.sub_bacia), cada TI, o entorno de 10 km e o resto
-- da sub-bacia (analise.zonas_focos, criada por sql/15_focos_mensais.sql).

-- 1. Legenda das classes que ocorrem na sub-bacia, com o grupo usado nas transições.
-- Algodão (62) aparece em 2015 e some em 2025; por isso a comparação de lavouras usa o grupo
-- lavoura_temporaria (soja, algodão e outras temporárias).
DROP TABLE IF EXISTS base.mapbiomas_legenda CASCADE;
CREATE TABLE base.mapbiomas_legenda (classe int PRIMARY KEY, nome text, grupo text, subgrupo text);
INSERT INTO base.mapbiomas_legenda VALUES
  ( 3, 'Formação Florestal',              'nativa',     'floresta'),
  ( 4, 'Formação Savânica',               'nativa',     'savana'),
  ( 6, 'Floresta Alagável',               'nativa',     'floresta'),
  (11, 'Campo Alagado e Área Pantanosa',  'nativa',     'campo'),
  (12, 'Formação Campestre',              'nativa',     'campo'),
  (29, 'Afloramento Rochoso',             'nativa',     'campo'),
  ( 9, 'Silvicultura',                    'antropica',  'silvicultura'),
  (15, 'Pastagem',                        'antropica',  'pastagem'),
  (20, 'Cana',                            'antropica',  'lavoura_temporaria'),
  (39, 'Soja',                            'antropica',  'lavoura_temporaria'),
  (41, 'Outras Lavouras Temporárias',     'antropica',  'lavoura_temporaria'),
  (62, 'Algodão',                         'antropica',  'lavoura_temporaria'),
  (21, 'Mosaico de Usos',                 'antropica',  'mosaico'),
  (24, 'Área Urbanizada',                 'antropica',  'urbano'),
  (25, 'Outras Áreas não Vegetadas',      'antropica',  'nao_vegetada'),
  (30, 'Mineração',                       'antropica',  'mineracao'),
  (33, 'Rio, Lago e Oceano',              'agua',       'agua');

-- 2. Zonas de análise
DROP TABLE IF EXISTS analise.zonas_mapbiomas CASCADE;
CREATE TABLE analise.zonas_mapbiomas AS
SELECT bacia AS area, 'bacia' AS zona, geom FROM base.sub_bacia
UNION ALL
SELECT area, zona, geom FROM analise.zonas_focos;
CREATE INDEX ON analise.zonas_mapbiomas USING gist (geom);

-- 3. Área por classe, ano e zona
DROP TABLE IF EXISTS analise.mapbiomas_classes CASCADE;
CREATE TABLE analise.mapbiomas_classes AS
WITH contagem AS (
  SELECT z.area, z.zona, r.ano, (ST_ValueCount(ST_Clip(r.rast, z.geom))).*
  FROM monitoramento.mapbiomas_cobertura r
  JOIN analise.zonas_mapbiomas z ON ST_Intersects(r.rast, z.geom)
)
SELECT c.area, c.zona, c.ano, c.value AS classe, l.nome, l.grupo, l.subgrupo,
       round(sum(c.count) * 0.09, 2) AS ha
FROM contagem c LEFT JOIN base.mapbiomas_legenda l ON l.classe = c.value
GROUP BY 1, 2, 3, 4, 5, 6, 7;

-- 4. Transições 2015 -> 2025 (código = classe_2015 * 100 + classe_2025)
DROP TABLE IF EXISTS analise.mapbiomas_transicao_2015_2025 CASCADE;
CREATE TABLE analise.mapbiomas_transicao_2015_2025 AS
WITH par AS (
  SELECT ST_MapAlgebra(a.rast, 1, b.rast, 1, '[rast1.val] * 100 + [rast2.val]', '16BUI') AS rast
  FROM monitoramento.mapbiomas_cobertura a
  JOIN monitoramento.mapbiomas_cobertura b
    ON a.ano = 2015 AND b.ano = 2025
   AND ST_UpperLeftX(a.rast) = ST_UpperLeftX(b.rast) AND ST_UpperLeftY(a.rast) = ST_UpperLeftY(b.rast)
), contagem AS (
  SELECT z.area, z.zona, (ST_ValueCount(ST_Clip(p.rast, z.geom))).*
  FROM par p JOIN analise.zonas_mapbiomas z ON ST_Intersects(p.rast, z.geom)
)
SELECT c.area, c.zona,
       c.value::int / 100 AS classe_2015, l1.nome AS nome_2015, l1.grupo AS grupo_2015,
       c.value::int % 100 AS classe_2025, l2.nome AS nome_2025, l2.grupo AS grupo_2025,
       round(sum(c.count) * 0.09, 2) AS ha
FROM contagem c
LEFT JOIN base.mapbiomas_legenda l1 ON l1.classe = c.value::int / 100
LEFT JOIN base.mapbiomas_legenda l2 ON l2.classe = c.value::int % 100
GROUP BY 1, 2, 3, 4, 5, 6, 7, 8;

-- 5. Resumo por zona: nativa, conversão, regeneração e floresta convertida (para comparar com o PRODES)
DROP TABLE IF EXISTS analise.mapbiomas_resumo CASCADE;
CREATE TABLE analise.mapbiomas_resumo AS
SELECT area, zona,
  sum(ha) FILTER (WHERE grupo_2015 = 'nativa')                                AS nativa_2015_ha,
  sum(ha) FILTER (WHERE grupo_2025 = 'nativa')                                AS nativa_2025_ha,
  sum(ha) FILTER (WHERE grupo_2015 = 'nativa' AND grupo_2025 = 'antropica')   AS nativa_para_antropica_ha,
  sum(ha) FILTER (WHERE grupo_2015 = 'antropica' AND grupo_2025 = 'nativa')   AS antropica_para_nativa_ha,
  sum(ha) FILTER (WHERE classe_2015 IN (3, 6) AND grupo_2025 = 'antropica')   AS floresta_para_antropica_ha
FROM analise.mapbiomas_transicao_2015_2025
GROUP BY 1, 2;

-- Conferência
SELECT * FROM analise.mapbiomas_resumo ORDER BY zona, area;
