$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$dockerCommand = Get-Command docker -ErrorAction SilentlyContinue
if ($dockerCommand) { $dockerExe = $dockerCommand.Source }
else {
    $dockerExe = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\resources\bin\docker.exe'
    if (-not (Test-Path -LiteralPath $dockerExe)) { throw 'Docker CLI tidak ditemukan.' }
}
Get-Content -Raw -LiteralPath (Join-Path $PSScriptRoot 'sql\06_transform_quality.sql') | & $dockerExe compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'
if ($LASTEXITCODE -ne 0) { throw 'Migrasi transform gagal.' }
& $dockerExe compose exec -T airflow python /opt/airflow/src/transform_clean.py
if ($LASTEXITCODE -ne 0) { throw 'Transform gagal; clean sebelumnya dipertahankan. Periksa pesan error dan staging.transform_issue.' }
Get-Content -LiteralPath (Join-Path $PSScriptRoot 'Verify_Transform.sql') -Raw |
    & $dockerExe compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1'
if ($LASTEXITCODE -ne 0) { throw 'Pemeriksaan hasil transform gagal.' }
Write-Host 'TRANSFORM_VERIFIED_OK - clean selesai; pemuatan fact DWH adalah tahap berikutnya.'
