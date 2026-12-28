# Backup DWH: pg_dump (format custom) -> cek integritas -> unggah ke MinIO bucket 'backup' + checksum.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$docker = (Get-Command docker -ErrorAction Stop).Source
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$name = "dwh_$stamp.dump"
$staging = Join-Path $PSScriptRoot 'data\backup_staging'
New-Item -ItemType Directory -Force -Path $staging | Out-Null

Write-Host "== pg_dump -> $name"
& $docker compose exec -T dwh-db sh -c ('pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /tmp/' + $name)
if ($LASTEXITCODE -ne 0) { throw 'pg_dump gagal.' }
& $docker compose exec -T dwh-db sh -c ('pg_restore --list /tmp/' + $name + ' > /dev/null')
if ($LASTEXITCODE -ne 0) { throw 'Berkas dump tidak lolos pemeriksaan integritas.' }

Write-Host '== jumlah baris saat backup'
$countsSql = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'sql\backup_counts.sql') -Raw
$counts = $countsSql | & $docker compose exec -T dwh-db sh -c 'exec psql -At -F "," -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
if ($LASTEXITCODE -ne 0) { throw 'Gagal menghitung baris.' }
$counts | Set-Content -LiteralPath (Join-Path $staging "dwh_$stamp.counts.txt") -Encoding ascii

& $docker compose cp ("dwh-db:/tmp/" + $name) (Join-Path $staging $name)
if ($LASTEXITCODE -ne 0) { throw 'Gagal menyalin dump keluar dari container.' }
& $docker compose exec -T dwh-db rm -f ("/tmp/" + $name)

Write-Host '== unggah ke MinIO'
& $docker compose exec -T airflow python /opt/airflow/src/backup_restore.py upload ("/opt/airflow/data/backup_staging/" + $name) ("/opt/airflow/data/backup_staging/dwh_$stamp.counts.txt")
if ($LASTEXITCODE -ne 0) { throw 'Unggah ke MinIO gagal.' }
Write-Host "BACKUP_OK $name"
