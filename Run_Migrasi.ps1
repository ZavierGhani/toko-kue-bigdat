# Menerapkan migrasi 10 lalu membuat ulang view mart (03, 08, 09, 13). Tidak menghapus data.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$dockerExe = (Get-Command docker -ErrorAction Stop).Source
foreach ($f in '10_migrasi_hapus_stok_negatif_cuaca_openmeteo.sql','03_mart.sql','08_penyelarasan_mart_produk.sql','09_penyelarasan_kalender_mart.sql','13_mart_prediksi.sql') {
    Write-Host "== $f"
    Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot "sql\$f") |
        & $dockerExe compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'
    if ($LASTEXITCODE -ne 0) { throw "Gagal pada $f" }
}
Write-Host 'MIGRASI_OK'
