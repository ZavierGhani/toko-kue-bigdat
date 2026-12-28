# Panduan gambar laporan UAS

Ada 15 kotak abu-abu di laporan yang perlu kamu ganti. Caranya: klik kotaknya, hapus, lalu pilih Insert > Pictures. Keterangan gambar di bawah kotak tetap dipakai.

## A. Diagram (buat di website)

| No | Gambar | Tool | Isi |
|---|---|---|---|
| 2.1 | Arsitektur dan alur data end-to-end | draw.io (app.diagrams.net) | Kiri ke kanan: Sumber data (CSV stok harian, master produk, Open-Meteo API, Nager.Date API + kalender resmi) -> Ingestion (Python) -> Data lake MinIO (bucket raw, backup) -> Staging PostgreSQL (raw, clean, reject log) -> Quality gate (5 cek) -> DWH skema dw (5 fakta, 11 dimensi) -> Data mart (view) -> Model ML (XGBoost) -> Dashboard Streamlit -> Insight dan rekomendasi. Gambar Airflow sebagai kotak besar yang membungkus Ingestion sampai Model ML, dengan label "Airflow, harian 02:00 WITA". Tambahkan panah putus-putus dari DWH ke "Backup ke MinIO". |
| 2.2 | Skema galaxy data warehouse | dbdiagram.io | Buka https://dbdiagram.io/d, hapus contoh, tempel seluruh isi `skema_dwh.dbml`. Taruh 5 tabel fact di tengah dan dimensi di sekelilingnya, lalu Export > PNG. |
| 2.4 | Urutan task DAG harian | draw.io | 8 kotak berurutan: sync_sumber_api (15 mnt) -> ingestion_raw (15) -> transform_clean (20) -> quality_gate (5) -> muat_dim_produk (5) -> muat_dwh (15) -> validasi_dwh (5) -> latih_model (45). Catatan di bawahnya: jadwal 02:00 WITA, retry 1 kali dengan jeda 5 menit. |

## B. Screenshot kode (dari VS Code)

Pakai tema terang biar jelas saat dicetak. Zoom VS Code secukupnya sampai potongan kodenya muat satu layar.

| No | File | Baris |
|---|---|---|
| 3.2 | src/fetch_external_raw.py | 32-66 (download, validate_weather) |
| 3.3 | src/fetch_external_raw.py | 68-84 (validate_holidays) |
| 3.4 | src/etl_tasks.py | 114-142 (quality_gate) |
| 3.6 | sql/02_dw.sql | 105-122 (CREATE TABLE dw.fact_stokharian) |
| 3.7 | dags/olilacakes_pipeline.py | 22-55, usahakan baris dag_id dan tags tidak kelihatan |
| 3.9 | src/ml_pipeline.py | 94-116 (baseline, metrics, wape_total_per_day, split_by_date) |

## C. Screenshot sistem (dari laptop kamu)

| No | Gambar | Cara |
|---|---|---|
| 2.3 | Container di Docker | Docker Desktop > Containers, atau `docker compose ps` di PowerShell |
| 3.1 | Konsol MinIO | http://localhost:9001, halaman Buckets (raw dan backup terlihat) |
| 3.5 | Hasil pipeline raw sampai clean | Output `.\Run_Pipeline.ps1` sampai baris PIPELINE_VERIFIED_OK |
| 3.8 | DAG di Airflow | http://localhost:8080 > DAG utama > Graph, satu run yang semuanya hijau |
| 3.10 | Backup dan restore | Output `.\Backup_DWH.ps1` (BACKUP_OK) dan `.\Restore_Test.ps1` (RESTORE_VERIFIED_OK) |
| L.1 | Lembar konsultasi | Foto atau scan lembar konsultasi |

## Sudah terisi (tidak perlu diganti)

- Screenshot dashboard: 4.1, 4.9 sampai 4.18.
- Grafik hasil pipeline ML (dari `data/ml_output`): 4.3 sampai 4.8.
- Grafik uji skala (dari `dokumentasi/grafik_uji_skala.png`): 4.2.
