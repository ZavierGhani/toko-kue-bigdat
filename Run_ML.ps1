# Menjalankan pipeline ML di dalam container Airflow dan menampilkan ringkasan hasil.
docker compose exec -T airflow python /opt/airflow/src/ml_pipeline.py
if ($LASTEXITCODE -ne 0) { Write-Host "ML_GAGAL"; exit 1 }
Get-Content -Raw .\sql\13_mart_prediksi.sql | docker compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
"SELECT nama_model, varian_fitur, round(mae::numeric,3) mae, round(rmse::numeric,3) rmse, round(r2::numeric,3) r2, round(wape::numeric,4) wape, dipilih FROM mart.v_evaluasi_model ORDER BY wape;" | docker compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
Write-Host "ML_VERIFIED_OK"
