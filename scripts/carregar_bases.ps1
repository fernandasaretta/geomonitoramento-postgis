# Baixa as bases públicas da região do piloto e carrega no banco piloto_geomonitoramento.
# Rodar depois de sql/01_estrutura.sql e scripts/carregar_funai.ps1 + sql/02_area_piloto.sql.
# Depois de rodar, executar sql/03_validar_geometrias.sql.
# A senha do banco vem do pgpass.conf do usuário.

$raiz  = Split-Path $PSScriptRoot -Parent
$brutos = Join-Path $raiz "dados\brutos"
$gdal  = Join-Path $PSScriptRoot "gdal.bat"
$pg    = "PG:host=localhost port=5432 user=postgres dbname=piloto_geomonitoramento"

# Caixa envolvente (lon/lat SIRGAS 2000): sub-bacia Papagaio e Sangue (sql/13_sub_bacia.sql),
# que já contém a área do piloto + 20 km. Até 09/12/2026 era -58.81, -13.26, -57.10, -11.77.
$xmin = -59.00; $ymin = -14.66; $xmax = -57.09; $ymax = -10.91
$bb = "$xmin,$ymin,$xmax,$ymax"

function Baixar($url, $arquivo) {
    New-Item -ItemType Directory -Force (Split-Path $arquivo) | Out-Null
    curl.exe -sS -L --max-time 900 -o $arquivo $url
    if ($LASTEXITCODE -ne 0) { Write-Warning "Falhou: $url" }
}

function Carregar($arquivo, $tabela, $extra = @()) {
    & $gdal ogr2ogr -f PostgreSQL $pg $arquivo -nln $tabela -overwrite `
        -t_srs EPSG:31981 -nlt PROMOTE_TO_MULTI -lco GEOMETRY_NAME=geom @extra
}

# PRODES: incremento anual de desmatamento (INPE TerraBrasilis)
$f = "$brutos\inpe\prodes_amz.geojson"
Baixar ("https://terrabrasilis.dpi.inpe.br/geoserver/prodes-legal-amz/ows?service=WFS&version=1.0.0" +
        "&request=GetFeature&typeName=prodes-legal-amz:yearly_deforestation&outputFormat=application/json&bbox=$bb") $f
Carregar $f "monitoramento.prodes_regiao"

# PRODES Amazônia: máscaras (acumulado até 2007, não floresta, resíduo)
foreach ($camada in "accumulated_deforestation_2007", "no_forest", "residual") {
    $f = "$brutos\inpe\prodes_$camada.geojson"
    Baixar ("https://terrabrasilis.dpi.inpe.br/geoserver/prodes-legal-amz/ows?service=WFS&version=1.0.0" +
            "&request=GetFeature&typeName=prodes-legal-amz:$camada&outputFormat=application/json&bbox=$bb") $f
}
Carregar "$brutos\inpe\prodes_accumulated_deforestation_2007.geojson" "monitoramento.prodes_acumulado_2007"
Carregar "$brutos\inpe\prodes_no_forest.geojson" "monitoramento.prodes_no_forest"
Carregar "$brutos\inpe\prodes_residual.geojson" "monitoramento.prodes_residual"

# PRODES e DETER Cerrado: o sul da sub-bacia (chapada dos Parecis) é Cerrado
foreach ($camada in "yearly_deforestation", "accumulated_deforestation_2000", "residual", "biome_border") {
    $f = "$brutos\inpe\prodes_cerrado_$camada.geojson"
    Baixar ("https://terrabrasilis.dpi.inpe.br/geoserver/prodes-cerrado-nb/ows?service=WFS&version=1.0.0" +
            "&request=GetFeature&typeName=prodes-cerrado-nb:$camada&outputFormat=application/json&bbox=$bb") $f
}
Carregar "$brutos\inpe\prodes_cerrado_yearly_deforestation.geojson" "monitoramento.prodes_cerrado_regiao"
Carregar "$brutos\inpe\prodes_cerrado_accumulated_deforestation_2000.geojson" "monitoramento.prodes_cerrado_acumulado_2000"
Carregar "$brutos\inpe\prodes_cerrado_residual.geojson" "monitoramento.prodes_cerrado_residual"
Carregar "$brutos\inpe\prodes_cerrado_biome_border.geojson" "base.limite_cerrado"
$f = "$brutos\inpe\deter_cerrado.geojson"
Baixar ("https://terrabrasilis.dpi.inpe.br/geoserver/deter-cerrado-nb/ows?service=WFS&version=1.0.0" +
        "&request=GetFeature&typeName=deter-cerrado-nb:deter_cerrado&outputFormat=application/json&bbox=$bb") $f
Carregar $f "monitoramento.deter_cerrado_regiao"

# DETER: alertas de desmatamento e degradação (INPE TerraBrasilis)
# Baixado em páginas (baixar_wfs.py): pedido único às vezes esgota o servidor
$f = "$brutos\inpe\deter_amz.geojson"
python -I "$PSScriptRoot\baixar_wfs.py" "https://terrabrasilis.dpi.inpe.br/geoserver/deter-amz/ows" `
    deter-amz:deter_amz $bb $f
Carregar $f "monitoramento.deter_regiao"

# SIGMINE: processos minerários (ANM, serviço ArcGIS)
$f = "$brutos\anm\sigmine_regiao.geojson"
Baixar ("https://geo.anm.gov.br/arcgis/rest/services/SIGMINE/dados_anm/MapServer/0/query?where=1%3D1" +
        "&geometry=$bb&geometryType=esriGeometryEnvelope&inSR=4674&spatialRel=esriSpatialRelIntersects" +
        "&outFields=*&outSR=4674&f=geojson") $f
Carregar $f "pressao.sigmine_regiao"

# CAR: imóveis rurais de MT (SICAR GeoServer)
# Baixado em páginas (baixar_wfs.py): o SICAR devolve no máximo 10.000 imóveis por pedido
$f = "$brutos\sicar\car_regiao.geojson"
python -I "$PSScriptRoot\baixar_wfs.py" "https://geoserver.car.gov.br/geoserver/sicar/wfs" `
    sicar:sicar_imoveis_mt $bb $f
Carregar $f "pressao.car_regiao" @("-s_srs", "EPSG:4674")

# Focos de calor, satélite de referência (INPE BDQueimadas), por ano
$primeiro = $true
foreach ($ano in 2024, 2025) {
    $zip = "$brutos\queimadas\focos_$ano.zip"
    Baixar "https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/anual/Brasil_sat_ref/focos_br_ref_$ano.zip" $zip
    Expand-Archive $zip -DestinationPath "$brutos\queimadas\$ano" -Force
    $csv = Get-ChildItem "$brutos\queimadas\$ano" -Recurse -Filter *.csv | Select-Object -First 1
    $modo = if ($primeiro) { "-overwrite" } else { "-append" }
    & $gdal ogr2ogr -f PostgreSQL $pg $csv.FullName -nln monitoramento.focos_regiao $modo `
        -oo X_POSSIBLE_NAMES=lon -oo Y_POSSIBLE_NAMES=lat -oo KEEP_GEOM_COLUMNS=NO `
        -s_srs EPSG:4326 -spat $xmin $ymin $xmax $ymax -t_srs EPSG:31981 -lco GEOMETRY_NAME=geom
    $primeiro = $false
}

# SIGEF: parcelas certificadas (INCRA). Desde dez/2026 o serviço oficial é o geoportal.incra.gov.br;
# os endereços antigos (certificacao e acervofundiario) saíram do ar.
$f = "$brutos\incra\sigef_regiao.geojson"
python -I "$PSScriptRoot\baixar_wfs.py" "https://geoportal.incra.gov.br/geoserver/wfs" `
    geonode:sigef_geo $bb $f parcela_codigo
Carregar $f "pressao.sigef_regiao" @("-s_srs", "EPSG:4674")
# Hidrografia, energia, rodovias e OSM: baixar_vetores_regionais.py, baixar_osm.py e carregar_bases_regionais.ps1
