# Carrega no banco piloto_geomonitoramento a cobertura MapBiomas (Coleção 11, 30 m) de 2015 e 2025,
# recortada na sub-bacia Papagaio e Sangue (base.sub_bacia, criada por sql/13_sub_bacia.sql).
# Os zips vêm da plataforma (https://plataforma.brasil.mapbiomas.org/), território Mato Grosso,
# Coverage 30m col. 11, e ficam em dados/brutos/mapbiomas.
# 2015 e não 2016: o período 2015 a 2025 corresponde aos anos PRODES 2016 a 2025 (ago/2015 a jul/2025).
# Depois de rodar, executar sql/17_mapbiomas.sql.
# A senha do banco vem do pgpass.conf do usuário.

$raiz   = Split-Path $PSScriptRoot -Parent
$brutos = Join-Path $raiz "dados\brutos\mapbiomas"
$proc   = Join-Path $raiz "dados\processados\mapbiomas"
$gdal   = Join-Path $PSScriptRoot "gdal.bat"
$pgbin  = "C:\Program Files\PostgreSQL\17\bin"
$pg     = "PG:host=localhost port=5432 user=postgres dbname=piloto_geomonitoramento"
$tabela = "monitoramento.mapbiomas_cobertura"

New-Item -ItemType Directory -Force $proc | Out-Null
$sql = Join-Path $proc "mapbiomas_cobertura.sql"
if (Test-Path $sql) { Remove-Item $sql }

$primeiro = $true
foreach ($ano in 2015, 2025) {
    $zip = Get-ChildItem $brutos -Filter "${ano}_coverage*.zip" | Select-Object -First 1
    if (-not $zip) { Write-Warning "Zip de $ano não encontrado"; continue }
    $tmp = Join-Path $env:TEMP "mapbiomas_$ano"
    Expand-Archive $zip.FullName -DestinationPath $tmp -Force
    $tif = Get-ChildItem $tmp -Filter "*.tif" | Select-Object -First 1

    # Reprojeta para SIRGAS 2000 / UTM 21S com vizinho mais próximo (classes) e grade alinhada (-tap),
    # para os dois anos ficarem pixel a pixel. O recorte usa o limite da sub-bacia direto do banco.
    $saida = Join-Path $proc "mapbiomas_${ano}_sub_bacia_31981.tif"
    & $gdal gdalwarp -overwrite -t_srs EPSG:31981 -tr 30 30 -tap -r near `
        -cutline $pg -csql "SELECT geom FROM base.sub_bacia WHERE bacia = 'Papagaio e Sangue'" `
        -crop_to_cutline -dstnodata 0 -ot Byte -co COMPRESS=DEFLATE $tif.FullName $saida
    Remove-Item $tmp -Recurse -Force

    # Na primeira carga recria a tabela (-d); na segunda acrescenta (-a). Coluna ano pelo nome do arquivo.
    $modo = if ($primeiro) { "-d" } else { "-a" }
    $primeiro = $false
    # Pelo cmd, para o SQL sair em ASCII puro (o Out-File do PowerShell 5.1 grava BOM)
    cmd /c "`"$pgbin\raster2pgsql.exe`" $modo -s 31981 -t 256x256 -N 0 -F `"$saida`" $tabela >> `"$sql`""
    Write-Host "  $ano -> $saida"
}

$env:PGCLIENTENCODING = "UTF8"
& "$pgbin\psql.exe" -h localhost -U postgres -d piloto_geomonitoramento -w -q -f $sql
& "$pgbin\psql.exe" -h localhost -U postgres -d piloto_geomonitoramento -w -c @"
ALTER TABLE $tabela ADD COLUMN IF NOT EXISTS ano int;
UPDATE $tabela SET ano = substring(filename from 'mapbiomas_(\d{4})')::int;
CREATE INDEX IF NOT EXISTS mapbiomas_cobertura_ano_idx ON $tabela (ano);
CREATE INDEX IF NOT EXISTS mapbiomas_cobertura_rast_idx ON $tabela USING gist (ST_ConvexHull(rast));
SELECT ano, count(*) AS blocos FROM $tabela GROUP BY ano ORDER BY ano;
"@
Remove-Item $sql
