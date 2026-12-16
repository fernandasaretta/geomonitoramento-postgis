-- Sub-bacia da análise regional (produto 2b), decidida em 09/12/2026.
-- As TIs Manoki e Menkü ficam no divisor entre o Rio do Sangue (Otto 448) e o Rio Papagaio
-- (Otto 4494, afluente do alto Juruena). Recorte: a bacia do Rio Papagaio inteira mais as
-- ottobacias de nível 4 do Rio do Sangue que tocam as TIs (4481 a 4486: baixo e médio Sangue,
-- com os afluentes Cravari, Treze de Maio e Membeca). O alto Sangue (4487 a 4489) fica fora.
-- Fonte: ANA, BHO 2017 1:50.000 (base.bho_area_448_449, carregada por carregar_bases_regionais.ps1).

DROP TABLE IF EXISTS base.sub_bacia_ottobacias CASCADE;
CREATE TABLE base.sub_bacia_ottobacias AS
SELECT cobacia,
       left(cobacia, 4) AS otto4,
       CASE WHEN cobacia LIKE '4494%' THEN 'Rio Papagaio' ELSE 'Rio do Sangue' END AS bacia,
       geom
FROM base.bho_area_448_449
WHERE cobacia LIKE '4494%'
   OR left(cobacia, 4) IN ('4481', '4482', '4483', '4484', '4485', '4486');
CREATE INDEX ON base.sub_bacia_ottobacias USING gist (geom);

-- Limite da sub-bacia (um polígono por bacia e um total)
DROP TABLE IF EXISTS base.sub_bacia CASCADE;
CREATE TABLE base.sub_bacia AS
SELECT bacia, ST_Multi(ST_Union(geom))::geometry(MultiPolygon, 31981) AS geom
FROM base.sub_bacia_ottobacias GROUP BY bacia
UNION ALL
SELECT 'Papagaio e Sangue', ST_Multi(ST_Union(geom))::geometry(MultiPolygon, 31981)
FROM base.sub_bacia_ottobacias;
CREATE INDEX ON base.sub_bacia USING gist (geom);

-- Trechos de drenagem dentro da sub-bacia
DROP TABLE IF EXISTS base.sub_bacia_rios CASCADE;
CREATE TABLE base.sub_bacia_rios AS
SELECT t.*
FROM base.bho_trecho_448_449 t
JOIN base.sub_bacia_ottobacias o ON t.cobacia = o.cobacia;
CREATE INDEX ON base.sub_bacia_rios USING gist (geom);

-- Conferência: área de cada bacia e se as TIs ficam inteiras dentro
SELECT bacia, round((ST_Area(geom) / 10000)::numeric) AS ha
FROM base.sub_bacia ORDER BY ha;

SELECT t.terrai_nome,
       round((100 * ST_Area(ST_Intersection(t.geom, s.geom)) / ST_Area(t.geom))::numeric, 1) AS pct_dentro
FROM base.tis_piloto t, base.sub_bacia s
WHERE s.bacia = 'Papagaio e Sangue';
