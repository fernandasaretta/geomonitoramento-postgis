-- Análise regional do piloto: uso do solo e vetores de pressão na sub-bacia Papagaio e Sangue,
-- com incidência sobre as Terras Indígenas (e Unidades de Conservação, se houver na sub-bacia).
-- Depende de sql/13_sub_bacia.sql e da carga das bases ampliada em 09/12/2026.
-- Irantxe fica dentro da Manoki; entra na conta da Manoki, para não contar a mesma área duas vezes.

-- 1. Áreas protegidas na sub-bacia
DROP TABLE IF EXISTS analise.areas_protegidas_sub_bacia CASCADE;
CREATE TABLE analise.areas_protegidas_sub_bacia AS
SELECT 'TI'::text AS tipo, t.terrai_nome AS nome, t.fase_ti AS situacao,
       ST_Multi(ST_CollectionExtract(ST_Intersection(t.geom, s.geom), 3))::geometry(MultiPolygon, 31981) AS geom
FROM base.tis_regiao t, base.sub_bacia s
WHERE s.bacia = 'Papagaio e Sangue' AND ST_Intersects(t.geom, s.geom) AND t.terrai_nome <> 'Irantxe'
UNION ALL
-- UCs: cadastro do ICMBio/MMA publicado no GeoServer do DNIT (base.ucs_regiao)
SELECT 'UC', u.nome, u.categoria,
       ST_Multi(ST_CollectionExtract(ST_Intersection(u.geom, s.geom), 3))::geometry(MultiPolygon, 31981)
FROM base.ucs_regiao u, base.sub_bacia s
WHERE s.bacia = 'Papagaio e Sangue' AND ST_Intersects(u.geom, s.geom);
CREATE INDEX ON analise.areas_protegidas_sub_bacia USING gist (geom);

-- 2. Desmatamento PRODES por ano e bacia (Amazônia e Cerrado), 2008 em diante
DROP TABLE IF EXISTS analise.desmatamento_sub_bacia CASCADE;
CREATE TABLE analise.desmatamento_sub_bacia AS
WITH p AS (
  SELECT 'Amazônia'::text AS bioma, year::int AS ano, geom FROM monitoramento.prodes_regiao
  UNION ALL
  SELECT 'Cerrado', year::int, geom FROM monitoramento.prodes_cerrado_regiao WHERE year::int >= 2008
)
SELECT s.bacia, p.bioma, p.ano,
       round(sum(ST_Area(CASE WHEN ST_Within(p.geom, s.geom) THEN p.geom
                              ELSE ST_Intersection(p.geom, s.geom) END))::numeric / 10000, 1) AS ha
FROM p JOIN base.sub_bacia s ON s.bacia <> 'Papagaio e Sangue' AND ST_Intersects(p.geom, s.geom)
GROUP BY 1, 2, 3
ORDER BY 1, 2, 3;

-- 3. Pressão sobre cada área protegida
DROP TABLE IF EXISTS analise.pressao_areas_protegidas CASCADE;
CREATE TABLE analise.pressao_areas_protegidas AS
SELECT a.tipo, a.nome, a.situacao,
       round((ST_Area(a.geom) / 10000)::numeric) AS ha_na_sub_bacia,
       round((100 * car.ha / (ST_Area(a.geom) / 10000))::numeric, 1) AS car_pct_sobreposto,
       -- CAR sobreposto (cadastros ativos, pendentes e suspensos; cancelados ficam fora).
       -- Os cadastros se sobrepõem entre si: a área usa a união dos polígonos, para não contar duas vezes.
       car.imoveis AS car_imoveis, car.ha AS car_ha_sobreposto,
       -- Processos minerários sobrepostos e a até 10 km
       min.processos AS mineracao_processos_sobrepostos, min.ha AS mineracao_ha_sobreposto,
       min10.processos AS mineracao_processos_ate_10km,
       -- Desmatamento PRODES dentro, 2008 em diante
       des.ha AS prodes_ha_desde_2008,
       -- Alertas DETER de desmatamento dentro, nos anos PRODES 2025 e 2026
       det.alertas AS deter_alertas_2025_2026, det.ha AS deter_ha_2025_2026,
       -- Vias dentro (km) e distância à PCH e à linha de transmissão mais próximas
       vias.km AS vias_osm_km,
       round(pch.dist / 1000, 1) AS dist_pch_km,
       round(lt.dist / 1000, 1) AS dist_linha_transmissao_km
FROM analise.areas_protegidas_sub_bacia a
CROSS JOIN LATERAL (
  SELECT count(*) AS imoveis,
         round(coalesce(ST_Area(ST_Intersection(ST_Union(c.geom), a.geom)), 0)::numeric / 10000) AS ha
  FROM pressao.car_regiao c
  WHERE c.status_imovel <> 'CA' AND ST_Intersects(c.geom, a.geom)
    AND NOT ST_Touches(c.geom, a.geom)) car
CROSS JOIN LATERAL (
  SELECT count(*) AS processos,
         round(coalesce(ST_Area(ST_Intersection(ST_Union(m.geom), a.geom)), 0)::numeric / 10000) AS ha
  FROM pressao.sigmine_regiao m
  WHERE ST_Intersects(m.geom, a.geom) AND NOT ST_Touches(m.geom, a.geom)) min
CROSS JOIN LATERAL (
  SELECT count(*) AS processos FROM pressao.sigmine_regiao m WHERE ST_DWithin(m.geom, a.geom, 10000)) min10
CROSS JOIN LATERAL (
  SELECT round(coalesce(sum(ST_Area(ST_Intersection(p.geom, a.geom))), 0)::numeric / 10000, 1) AS ha
  FROM (SELECT geom FROM monitoramento.prodes_regiao
        UNION ALL SELECT geom FROM monitoramento.prodes_cerrado_regiao WHERE year::int >= 2008) p
  WHERE ST_Intersects(p.geom, a.geom)) des
CROSS JOIN LATERAL (
  SELECT count(*) AS alertas,
         round(coalesce(ST_Area(ST_Intersection(ST_Union(d.geom), a.geom)), 0)::numeric / 10000, 1) AS ha
  FROM monitoramento.deter_regiao d
  WHERE d.classname IN ('DESMATAMENTO_CR', 'DESMATAMENTO_VEG', 'MINERACAO')
    AND d.view_date >= '2024-08-01' AND ST_Intersects(d.geom, a.geom)) det
CROSS JOIN LATERAL (
  SELECT round(coalesce(sum(ST_Length(ST_Intersection(v.geom, a.geom))), 0)::numeric / 1000, 1) AS km
  FROM pressao.vias_osm v WHERE ST_Intersects(v.geom, a.geom)) vias
CROSS JOIN LATERAL (
  SELECT ST_Distance(e.geom, a.geom)::numeric AS dist
  FROM pressao.energia_pch e ORDER BY e.geom <-> a.geom LIMIT 1) pch
CROSS JOIN LATERAL (
  SELECT ST_Distance(e.geom, a.geom)::numeric AS dist
  FROM pressao.energia_linhas_transmissao e ORDER BY e.geom <-> a.geom LIMIT 1) lt
ORDER BY a.tipo, a.nome;
COMMENT ON TABLE analise.pressao_areas_protegidas IS
  'Vetores de pressão sobre cada área protegida da sub-bacia Papagaio e Sangue (CAR, SIGMINE, PRODES, DETER, vias, energia)';

-- 4. Resumo da sub-bacia por bacia
DROP TABLE IF EXISTS analise.resumo_sub_bacia CASCADE;
CREATE TABLE analise.resumo_sub_bacia AS
SELECT s.bacia,
       round((ST_Area(s.geom) / 10000)::numeric) AS ha,
       (SELECT round(sum(ha)) FROM analise.desmatamento_sub_bacia d
         WHERE d.bacia = s.bacia AND d.ano BETWEEN 2016 AND 2025) AS prodes_ha_2016_2025,
       (SELECT count(*) FROM pressao.car_regiao c
         WHERE c.status_imovel <> 'CA' AND ST_Intersects(ST_PointOnSurface(c.geom), s.geom)) AS car_imoveis,
       (SELECT count(*) FROM pressao.sigmine_regiao m WHERE ST_Intersects(ST_PointOnSurface(m.geom), s.geom))
         AS mineracao_processos,
       (SELECT count(*) FROM pressao.sigmine_regiao m
         WHERE m.fase IN ('LAVRA GARIMPEIRA', 'REQUERIMENTO DE LAVRA GARIMPEIRA')
           AND ST_Intersects(ST_PointOnSurface(m.geom), s.geom)) AS garimpo_processos,
       (SELECT round(sum(ST_Length(ST_Intersection(v.geom, s.geom)))::numeric / 1000)
          FROM pressao.vias_osm v WHERE ST_Intersects(v.geom, s.geom)) AS vias_osm_km,
       (SELECT count(*) FROM pressao.energia_pch e WHERE ST_Intersects(e.geom, s.geom)) AS pch,
       (SELECT count(*) FROM monitoramento.focos_regiao f WHERE ST_Intersects(f.geom, s.geom)) AS focos_2024_2025
FROM base.sub_bacia s
ORDER BY s.bacia;

SELECT * FROM analise.resumo_sub_bacia;
SELECT tipo, nome, situacao, ha_na_sub_bacia, car_imoveis, car_ha_sobreposto, car_pct_sobreposto,
       mineracao_processos_sobrepostos, mineracao_processos_ate_10km, prodes_ha_desde_2008,
       deter_alertas_2025_2026, deter_ha_2025_2026, vias_osm_km, dist_pch_km, dist_linha_transmissao_km
FROM analise.pressao_areas_protegidas;
SELECT bacia, ano, sum(ha) AS ha FROM analise.desmatamento_sub_bacia
WHERE ano >= 2016 GROUP BY 1, 2 ORDER BY 1, 2;
