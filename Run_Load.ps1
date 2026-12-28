# Memuat DWH (dimensi waktu + 4 fakta) dari snapshot clean, lalu memverifikasi dan menguji view mart.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$dockerExe = (Get-Command docker -ErrorAction Stop).Source
Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'sql\11_load_dwh.sql') | & $dockerExe compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'
if ($LASTEXITCODE -ne 0) { throw 'Muat DWH gagal; transaksi dibatalkan, isi sebelumnya utuh.' }
Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Verify_Load.sql') -Raw |
    & $dockerExe compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'
if ($LASTEXITCODE -ne 0) { throw 'Verifikasi DWH gagal.' }
Write-Host 'LOAD_DWH_VERIFIED_OK'
