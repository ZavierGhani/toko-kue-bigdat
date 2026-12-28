$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$dockerCommand = Get-Command docker -ErrorAction SilentlyContinue
if ($dockerCommand) { $dockerExe = $dockerCommand.Source }
else {
    $dockerExe = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin\docker.exe'
    if (-not (Test-Path -LiteralPath $dockerExe)) { throw 'Docker CLI tidak ditemukan.' }
}
& $dockerExe compose ps
if ($LASTEXITCODE -ne 0) { throw 'Docker belum dapat diakses.' }
Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'sql\05_ingestion_audit.sql') | & $dockerExe compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'
if ($LASTEXITCODE -ne 0) { throw 'Migrasi gagal; ingestion tidak dijalankan.' }
& $dockerExe compose exec -T airflow python /opt/airflow/src/ingest_raw.py --dry-run
if ($LASTEXITCODE -ne 0) { throw 'Pemeriksaan file sumber gagal; ingestion tidak dijalankan.' }
& $dockerExe compose exec -T airflow python /opt/airflow/src/ingest_raw.py
if ($LASTEXITCODE -ne 0) { throw 'Ingestion gagal. Periksa output sumber dan error_type.' }
Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Verify_Ingestion.sql') -Raw |
    & $dockerExe compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'
if ($LASTEXITCODE -ne 0) { throw 'Query verifikasi gagal.' }
Write-Host 'INGESTION_RAW_OK - hanya raw/staging; transform dan DWH belum dijalankan.'
