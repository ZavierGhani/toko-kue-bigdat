# Uji restore: ambil backup terbaru dari MinIO, pulihkan ke database TERPISAH (olilacakes_restore_test),
# bandingkan jumlah baris dengan saat backup. Database produksi tidak disentuh.
param([switch]$KeepTestDb)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$docker = (Get-Command docker -ErrorAction Stop).Source
$staging = Join-Path $PSScriptRoot 'data\backup_staging'
New-Item -ItemType Directory -Force -Path $staging | Out-Null
$testDb = 'olilacakes_restore_test'

Write-Host '== ambil backup terbaru dari MinIO'
& $docker compose exec -T airflow python /opt/airflow/src/backup_restore.py fetch-latest /opt/airflow/data/backup_staging
if ($LASTEXITCODE -ne 0) { throw 'Gagal mengambil backup dari MinIO.' }
$dump = Get-ChildItem $staging -Filter 'dwh_*.dump' | Sort-Object Name | Select-Object -Last 1
$counts = Join-Path $staging ($dump.BaseName + '.counts.txt')
Write-Host "Backup yang dipulihkan: $($dump.Name)"

& $docker compose cp $dump.FullName ("dwh-db:/tmp/" + $dump.Name)
if ($LASTEXITCODE -ne 0) { throw 'Gagal menyalin dump ke container.' }

Write-Host "== pulihkan ke database uji $testDb"
"DROP DATABASE IF EXISTS $testDb;`nCREATE DATABASE $testDb;" | & $docker compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1'
if ($LASTEXITCODE -ne 0) { throw 'Gagal membuat database uji.' }
& $docker compose exec -T dwh-db sh -c ('pg_restore --exit-on-error --no-owner -U "$POSTGRES_USER" -d ' + $testDb + ' /tmp/' + $dump.Name)
if ($LASTEXITCODE -ne 0) { throw 'Restore gagal.' }

Write-Host '== bandingkan jumlah baris'
$countsSql = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'sql\backup_counts.sql') -Raw
$restored = $countsSql | & $docker compose exec -T dwh-db sh -c ('exec psql -At -F "," -U "$POSTGRES_USER" -d ' + $testDb)
$expected = Get-Content -LiteralPath $counts
$diff = Compare-Object ($expected | ForEach-Object { $_.Trim() }) ($restored | ForEach-Object { $_.Trim() })
$restored | ForEach-Object { Write-Host $_ }
if (-not $KeepTestDb) {
    "DROP DATABASE IF EXISTS $testDb;" | & $docker compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d postgres' | Out-Null
}
& $docker compose exec -T dwh-db rm -f ("/tmp/" + $dump.Name)
if ($diff) { $diff | Format-Table | Out-String | Write-Host; throw 'Jumlah baris hasil restore berbeda dari saat backup.' }
Write-Host "RESTORE_VERIFIED_OK $($dump.Name)"
