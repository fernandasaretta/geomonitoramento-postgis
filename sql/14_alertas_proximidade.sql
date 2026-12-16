-- Perguntas 2 e 3 do piloto:
--   2. Onde estão os alertas mais próximos do limite da TI?
--   3. Quais alertas ficam perto de estradas e rios (vetores de acesso)?
-- Base: DETER Amazônia (monitoramento.deter_regiao), série inteira (ago/2016 a nov/2026),
-- recortado nas zonas do piloto (TI e entorno de 10 km).
-- Ano PRODES: agosto a julho (o ano 2026 vai de 01/08/2025 a 31/07/2026).
-- Vias: OpenStreetMap (pressao.vias_osm, todas as classes, inclusive ramais) e DNIT (pressao.rodovias_dnit).
-- Rios: ANA BHO 2017 1:50.000 (base.bho_trecho_regiao).

-- 1. Um registro por alerta e zona, com as distâncias
DROP TABLE IF EXISTS analise.alertas_piloto CASCADE;
CREATE TABLE analise.alertas_piloto AS
WITH recorte AS (
  SELECT t.gid AS deter_id, t.classname, t.view_date,
         CASE WHEN t.classname IN ('DESMATAMENTO_CR', 'DESMATAMENTO_VEG', 'MINERACAO') THEN 'desmatamento'
              WHEN t.classname IN ('DEGRADACAO', 'CS_GEOMETRICO', 'CS_DESORDENADO') THEN 'degradacao_corte_seletivo'
              WHEN t.classname = 'CICATRIZ_DE_QUEIMADA' THEN 'cicatriz_queimada'
              ELSE 'outro' END AS grupo,
         extract(year FROM t.view_date + interval '5 months')::int AS ano_prodes,
         a.terrai_nome, a.zona,
         ST_Multi(ST_CollectionExtract(ST_Intersection(t.geom, a.geom), 3))::geometry(MultiPolygon, 31981) AS geom
  FROM monitoramento.deter_regiao t
  JOIN base.area_piloto a ON ST_Intersects(t.geom, a.geom)
)
SELECT row_number() OVER (ORDER BY r.terrai_nome, r.zona, r.view_date, r.deter_id) AS id,
       r.deter_id, r.classname, r.grupo, r.view_date, r.ano_prodes, r.terrai_nome, r.zona,
       round((ST_Area(r.geom) / 10000)::numeric, 2) AS area_ha,
       -- Fora da TI: distância até a TI. Dentro: distância até o limite, por dentro.
       round(CASE WHEN r.zona = 'ti' THEN ST_Distance(r.geom, ST_Boundary(ti.geom))
                  ELSE ST_Distance(r.geom, ti.geom) END)::int AS dist_limite_m,
       via.highway AS via_osm_classe,
       round(via.dist)::int AS dist_via_osm_m,
       round(rod.dist)::int AS dist_rodovia_dnit_m,
       rio.noriocomp AS rio_nome,
       round(rio.dist)::int AS dist_rio_m,
       r.geom
FROM recorte r
JOIN base.tis_piloto ti USING (terrai_nome)
CROSS JOIN LATERAL (
  SELECT v.highway, ST_Distance(v.geom, r.geom) AS dist
  FROM pressao.vias_osm v ORDER BY v.geom <-> r.geom LIMIT 1) via
CROSS JOIN LATERAL (
  SELECT ST_Distance(d.geom, r.geom) AS dist
  FROM pressao.rodovias_dnit d ORDER BY d.geom <-> r.geom LIMIT 1) rod
CROSS JOIN LATERAL (
  SELECT b.noriocomp, ST_Distance(b.geom, r.geom) AS dist
  FROM base.bho_trecho_regiao b ORDER BY b.geom <-> r.geom LIMIT 1) rio
WHERE NOT ST_IsEmpty(r.geom);

ALTER TABLE analise.alertas_piloto ADD PRIMARY KEY (id);
CREATE INDEX ON analise.alertas_piloto USING gist (geom);
COMMENT ON TABLE analise.alertas_piloto IS
  'Alertas DETER nas zonas do piloto, com distância ao limite da TI, à via (OSM), à rodovia (DNIT) e ao rio (BHO)';

-- 2. Pergunta 2: alertas de desmatamento fora da TI por faixa de distância ao limite, nos dois últimos anos PRODES
SELECT terrai_nome,
       CASE WHEN dist_limite_m <= 1000 THEN '1. até 1 km'
            WHEN dist_limite_m <= 3000 THEN '2. 1 a 3 km'
            WHEN dist_limite_m <= 5000 THEN '3. 3 a 5 km'
            ELSE '4. 5 a 10 km' END AS faixa,
       count(*) AS alertas, sum(area_ha) AS ha
FROM analise.alertas_piloto
WHERE zona = 'entorno_10km' AND grupo = 'desmatamento' AND ano_prodes >= 2025
GROUP BY 1, 2 ORDER BY 1, 2;

-- Os 10 alertas (qualquer grupo) mais próximos do limite, fora da TI, nos dois últimos anos PRODES
SELECT terrai_nome, classname, view_date, area_ha, dist_limite_m, via_osm_classe, dist_via_osm_m
FROM analise.alertas_piloto
WHERE zona = 'entorno_10km' AND ano_prodes >= 2025
ORDER BY dist_limite_m, area_ha DESC
LIMIT 10;

-- 3. Pergunta 3: parte da área de alerta a até 1 km de via ou de rio, comparada com a parte do território
--    que fica a até 1 km de via ou de rio. Se o alerta se concentra perto das vias mais que o território,
--    a via funciona como vetor de acesso.
WITH faixa_vias AS (
  SELECT a.terrai_nome, a.zona, ST_Intersection(a.geom, ST_Union(ST_Buffer(v.geom, 1000))) AS geom
  FROM base.area_piloto a JOIN pressao.vias_osm v ON ST_DWithin(v.geom, a.geom, 1000)
  GROUP BY a.terrai_nome, a.zona, a.geom
), faixa_rios AS (
  SELECT a.terrai_nome, a.zona, ST_Intersection(a.geom, ST_Union(ST_Buffer(b.geom, 1000))) AS geom
  FROM base.area_piloto a JOIN base.bho_trecho_regiao b ON ST_DWithin(b.geom, a.geom, 1000)
  GROUP BY a.terrai_nome, a.zona, a.geom
), territorio AS (
  SELECT a.terrai_nome, a.zona,
         round((100 * ST_Area(fv.geom) / ST_Area(a.geom))::numeric, 1) AS pct_area_ate_1km_via,
         round((100 * ST_Area(fr.geom) / ST_Area(a.geom))::numeric, 1) AS pct_area_ate_1km_rio
  FROM base.area_piloto a
  LEFT JOIN faixa_vias fv USING (terrai_nome, zona)
  LEFT JOIN faixa_rios fr USING (terrai_nome, zona)
), alertas AS (
  SELECT terrai_nome, zona, count(*) AS alertas, sum(area_ha) AS ha,
         round(100 * sum(area_ha) FILTER (WHERE dist_via_osm_m <= 1000) / sum(area_ha), 1) AS pct_alerta_ate_1km_via,
         round(100 * sum(area_ha) FILTER (WHERE dist_rio_m <= 1000) / sum(area_ha), 1) AS pct_alerta_ate_1km_rio
  FROM analise.alertas_piloto
  WHERE grupo = 'desmatamento'
  GROUP BY 1, 2
)
SELECT * FROM alertas JOIN territorio USING (terrai_nome, zona) ORDER BY 1, 2;

-- Classe da via mais próxima dos alertas de desmatamento (ramais são track e unclassified no OSM)
SELECT terrai_nome, via_osm_classe, count(*) AS alertas, sum(area_ha) AS ha,
       round(avg(dist_via_osm_m)) AS dist_media_m
FROM analise.alertas_piloto
WHERE grupo = 'desmatamento'
GROUP BY 1, 2 ORDER BY 1, 4 DESC;
