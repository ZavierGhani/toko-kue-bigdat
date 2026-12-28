# Menjalankan pipeline penuh raw -> clean: ambil Open-Meteo + Nager.Date, arsip ke MinIO,
# aktifkan sumber, ingestion, transform, lalu verifikasi. Jalankan Run_Migrasi.ps1 lebih dulu.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$dockerExe = (Get-Command docker -ErrorAction Stop).Source
& $dockerExe compose exec -T airflow python /opt/airflow/src/scheduled_pipeline.py
if ($LASTEXITCODE -ne 0) { throw 'Rencana pipeline gagal.' }
& $dockerExe compose exec -T airflow python /opt/airflow/src/scheduled_pipeline.py --run
if ($LASTEXITCODE -ne 0) { throw 'Pipeline gagal; lihat logs/pipeline/latest_run.json (kode error saja, tanpa kredensial).' }
Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Verify_Transform.sql') -Raw |
    & $dockerExe compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'
if ($LASTEXITCODE -ne 0) { throw 'Verifikasi gagal.' }
Write-Host 'PIPELINE_VERIFIED_OK'
