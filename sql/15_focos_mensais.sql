-- Pergunta 4 do piloto: quantos focos de calor por mês, dentro e fora da TI?
-- Base: BDQueimadas/INPE, satélite de referência (monitoramento.focos_regiao), 2024 e 2025.
-- Zonas: cada TI, o entorno de 10 km e o resto da sub-bacia Papagaio e Sangue (fora das zonas do piloto).
-- Como as zonas têm tamanhos muito diferentes, a comparação usa a densidade (focos por 100 mil ha).

-- 1. Zonas de comparação
DROP TABLE IF EXISTS analise.zonas_focos CASCADE;
CREATE TABLE analise.zonas_focos AS
SELECT terrai_nome AS area, zona, geom FROM base.area_piloto
UNION ALL
SELECT 'Sub-bacia', 'resto_sub_bacia',
       ST_Multi(ST_CollectionExtract(ST_Difference(s.geom, (SELECT ST_Union(geom) FROM base.area_piloto)), 3))
FROM base.sub_bacia s WHERE s.bacia = 'Papagaio e Sangue';
CREATE INDEX ON analise.zonas_focos USING gist (geom);

-- 2. Focos por mês e zona
DROP TABLE IF EXISTS analise.focos_mensais CASCADE;
CREATE TABLE analise.focos_mensais AS
WITH meses AS (
  SELECT generate_series('2024-01-01'::date, '2025-12-01'::date, interval '1 month')::date AS mes
), focos AS (
  SELECT z.area, z.zona, date_trunc('month', f.data_pas::timestamp)::date AS mes, count(*) AS focos
  FROM monitoramento.focos_regiao f
  JOIN analise.zonas_focos z ON ST_Intersects(f.geom, z.geom)
  GROUP BY 1, 2, 3
)
SELECT z.area, z.zona, m.mes,
       coalesce(f.focos, 0) AS focos,
       round(coalesce(f.focos, 0) * 100000 / (ST_Area(z.geom) / 10000)::numeric, 2) AS focos_por_100mil_ha
FROM analise.zonas_focos z
CROSS JOIN meses m
LEFT JOIN focos f ON f.area = z.area AND f.zona = z.zona AND f.mes = m.mes
ORDER BY 1, 2, 3;
COMMENT ON TABLE analise.focos_mensais IS
  'Focos de calor por mês (2024 e 2025) nas TIs, nos entornos de 10 km e no resto da sub-bacia, com densidade';

-- 3. Total por ano e zona, com densidade
SELECT area, zona, extract(year FROM mes)::int AS ano, sum(focos) AS focos,
       round(sum(focos) * 100000 / (SELECT ST_Area(geom) / 10000 FROM analise.zonas_focos z
                                     WHERE z.area = fm.area AND z.zona = fm.zona)::numeric, 1) AS focos_por_100mil_ha
FROM analise.focos_mensais fm
GROUP BY 1, 2, 3 ORDER BY 3, 1, 2;

-- 4. Meses com mais focos (todas as zonas juntas)
SELECT mes, sum(focos) AS focos
FROM analise.focos_mensais GROUP BY 1 ORDER BY 2 DESC LIMIT 6;

-- 5. Conferência: focos da caixa que caem em alguma zona
SELECT (SELECT count(*) FROM monitoramento.focos_regiao) AS focos_caixa,
       (SELECT sum(focos) FROM analise.focos_mensais) AS focos_nas_zonas;
