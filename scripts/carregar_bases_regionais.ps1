# Carrega no banco piloto_geomonitoramento as bases regionais do produto 2b,
# já baixadas por baixar_vetores_regionais.py e baixar_osm.py.
# Depois de rodar, executar sql/13_sub_bacia.sql.
# A senha do banco vem do pgpass.conf do usuário.

$raiz   = Split-Path $PSScriptRoot -Parent
$brutos = Join-Path $raiz "dados\brutos"
$gdal   = Join-Path $PSScriptRoot "gdal.bat"
$pg     = "PG:host=localhost port=5432 user=postgres dbname=piloto_geomonitoramento"

function Carregar($arquivo, $tabela, $srs = "EPSG:4674") {
    if (-not (Test-Path $arquivo)) { Write-Warning "Não encontrado: $arquivo"; return }
    & $gdal ogr2ogr -f PostgreSQL $pg $arquivo -nln $tabela -overwrite `
        -s_srs $srs -t_srs EPSG:31981 -nlt PROMOTE_TO_MULTI -lco GEOMETRY_NAME=geom -lco FID=fid
    Write-Host "  $tabela"
}

# Hidrografia ANA (BHO 2017 1:50.000): caixa do piloto e bacias Otto 448 e 449 inteiras
Carregar "$brutos\ana\bho50k_area_drenagem.geojson"          "base.bho_area_regiao"
Carregar "$brutos\ana\bho50k_trecho_drenagem.geojson"        "base.bho_trecho_regiao"
Carregar "$brutos\ana\bho50k_area_drenagem_448_449.geojson"  "base.bho_area_448_449"
Carregar "$brutos\ana\bho50k_trecho_drenagem_448_449.geojson" "base.bho_trecho_448_449"

# Energia (EPE, com dados ANEEL)
Carregar "$brutos\energia\pch_existente.geojson"                "pressao.energia_pch"
Carregar "$brutos\energia\pch_planejado.geojson"                "pressao.energia_pch_planejada"
Carregar "$brutos\energia\cgh_existente.geojson"                "pressao.energia_cgh"
Carregar "$brutos\energia\ute_biomassa_existente.geojson"       "pressao.energia_ute_biomassa"
Carregar "$brutos\energia\plantas_etanol.geojson"               "pressao.energia_plantas_etanol"
Carregar "$brutos\energia\subestacoes_existente.geojson"        "pressao.energia_subestacoes"
Carregar "$brutos\energia\linhas_transmissao_existente.geojson" "pressao.energia_linhas_transmissao"

# Petróleo e gás (ANP): o serviço da EPE devolve os blocos sem geometria, então não carregam aqui.
# Os atributos ficam em dados/brutos/anp; a geometria precisa vir do GeoMaps da ANP.

# Rodovias federais e estaduais (DNIT, SNV) e vias do OpenStreetMap
Carregar "$brutos\dnit\snv_rodovias.geojson" "pressao.rodovias_dnit"
Carregar "$brutos\osm\vias_regiao.geojson"   "pressao.vias_osm" "EPSG:4326"

# Unidades de Conservação (cadastro ICMBio/MMA no GeoServer do DNIT; o do INPE estava fora em 16/12/2026)
$f = "$brutos\dnit\ucs_regiao.geojson"
curl.exe -sS -L --max-time 200 -o $f ("https://servicos.dnit.gov.br/dnitgeo/geoserver/vgeo/wfs?service=WFS&version=1.0.0" +
    "&request=GetFeature&typeName=vgeo:vw_unid_conserv&outputFormat=application/json&srsName=EPSG:4674" +
    "&bbox=-59.00,-14.66,-57.09,-10.91,EPSG:4674")
Carregar $f "base.ucs_regiao"
