-- Corrige geometrias inválidas das bases públicas depois de cada carga.
-- Polígonos com autointerseção quebram as operações de interseção (erro GEOS TopologyException).
-- ST_MakeValid conserta; ST_CollectionExtract(..., 3) mantém só a parte poligonal.
-- Passa por todas as tabelas de polígonos dos esquemas base, monitoramento e pressao
-- (até 09/12/2026 tratava só PRODES e DETER Amazônia).

DO $$
DECLARE
  t record;
  n integer;
BEGIN
  FOR t IN
    SELECT g.f_table_schema AS esquema, g.f_table_name AS tabela, g.f_geometry_column AS coluna
    FROM geometry_columns g
    JOIN information_schema.tables i
      ON i.table_schema = g.f_table_schema AND i.table_name = g.f_table_name
     AND i.table_type = 'BASE TABLE'
    WHERE g.f_table_schema IN ('base', 'monitoramento', 'pressao')
      AND g.type IN ('MULTIPOLYGON', 'POLYGON')
    ORDER BY 1, 2
  LOOP
    EXECUTE format('SELECT count(*) FROM %I.%I WHERE NOT ST_IsValid(%I)', t.esquema, t.tabela, t.coluna)
      INTO n;
    IF n > 0 THEN
      EXECUTE format(
        'UPDATE %I.%I SET %I = ST_Multi(ST_CollectionExtract(ST_MakeValid(%I), 3)) WHERE NOT ST_IsValid(%I)',
        t.esquema, t.tabela, t.coluna, t.coluna, t.coluna);
      RAISE NOTICE 'CORRIGIDAS %.%: %', t.esquema, t.tabela, n;
    END IF;
  END LOOP;
END $$;
