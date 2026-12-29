# Big Data Toko Kue Banjarbaru: Pipeline, Data Warehouse, Machine Learning, dan Dashboard

Proyek UAS Kecerdasan Bisnis (bidang Big Data), lanjutan UTS perancangan data warehouse.
Judul laporan: *Implementasi Big Data dan Machine Learning untuk Optimalisasi Produksi dan Pengelolaan Stok Toko Kue di Banjarbaru*.

Data harian 110 produk, periode 1 Januari 2025 sampai 31 Oktober 2026 (73.590 baris, 669 hari), digabung dengan cuaca harian dan kalender hari khusus.

## Alur end to end

```
Masalah bisnis -> Sumber data -> Ingestion -> Data lake (MinIO) -> ETL (staging raw -> clean)
-> Quality gate -> DWH + data mart (PostgreSQL) -> Machine learning -> Dashboard -> Insight -> Rekomendasi
```

Seluruh tahap dari sinkronisasi API sampai pelatihan model berjalan otomatis setiap hari pukul 02:00 WITA lewat Apache Airflow.

| Komponen | Teknologi |
|---|---|
| Infrastruktur | Docker Compose (5 layanan) |
| Data lake | MinIO, bucket `raw` (data sumber dan arsip respons API) dan `backup` |
| Staging, DWH, mart | PostgreSQL 16, skema `staging`, `dw`, `mart` |
| Orkestrasi | Apache Airflow 2.9.3, LocalExecutor |
| Machine learning | XGBoost 3.4.1, pembanding MA7 dan seasonal naive 7 |
| Dashboard | Streamlit 1.40.2 + Plotly |

## Sumber data

| Sumber | Isi | Cara masuk |
|---|---|---|
| `data/raw_sources/` (CSV stok harian) | Stok awal, masuk, terjual, ditarik, stok akhir per produk per hari | File, di-hash SHA-256 lalu diunggah ke MinIO |
| `data/raw_sources/` (CSV master produk) | 110 produk: kategori, lokasi simpan, batas simpan, harga | File |
| Open-Meteo Historical Weather API | Suhu, kelembapan, curah hujan, jam hujan harian Banjarbaru | API tanpa key, respons mentah diarsipkan ke MinIO |
| Nager.Date API v3 + kalender resmi | Libur nasional, cuti bersama, Ramadan, libur sekolah | API tanpa key + berkas pelengkap |

Libur sekolah hanya terisi untuk hari yang terverifikasi (56 hari positif). Nilai kosong berarti belum terverifikasi, bukan 0.

**Catatan kerahasiaan data:** CSV stok harian, master produk, data hasil pembersihan, model terlatih, dan detail per produk tidak diunggah ke repo ini karena data toko bersifat rahasia. Untuk menjalankan pipeline, letakkan `Data_harian.csv` dan `Master_sku.csv` di `data/raw_sources/`.

## Aturan bisnis utama

- `penjualan_pelanggan = terjual - jumlah_ditarik` (target model)
- Persen ditarik = `jumlah_ditarik / produksi`
- `sell_through = penjualan_pelanggan / (stok_awal + masuk)`
- `flag_habis`: stok akhir 0, tidak ada penarikan, dan ada penjualan
- Status produksi per produk: *cenderung kelebihan* (ditarik minimal 10% produksi), *cenderung kurang* (habis pada minimal 15% hari buka), *kelebihan dan sering habis* (keduanya), selain itu *cukup pas*

## Quality gate

Sebelum DWH dimuat, task `quality_gate` memeriksa lima hal dan menghentikan pipeline bila satu saja gagal:

| Kode | Pemeriksaan |
|---|---|
| `QG_BUSINESS_RULE` | Penjualan pelanggan dan flag habis sesuai aturan |
| `QG_STOCK_BALANCE` | Stok awal + masuk - terjual = stok akhir, dan stok akhir tidak negatif |
| `QG_DUPLICATE_GRAIN` | Tidak ada pasangan tanggal dan produk yang ganda |
| `QG_WEATHER_COVERAGE` | Setiap tanggal stok punya data cuaca |
| `QG_CALENDAR_COVERAGE` | Setiap tanggal stok punya data kalender |

## Struktur repositori

```
dags/            DAG Airflow (8 task: sync API -> ingestion -> transform -> quality gate
                 -> dimensi produk -> muat DWH -> validasi -> latih model)
src/             ingestion, adapter API, transform dan aturan kualitas, task Airflow,
                 pipeline ML, backup dan restore
sql/             DDL staging, dw, mart; pemuatan DWH; migrasi; verifikasi; angka insight
sql/init/        skrip yang membangun DWH otomatis saat database pertama kali dibuat
dashboard/       aplikasi Streamlit, gaya tampilan, modul simulasi, aset, Dockerfile
data/            dataset sumber, snapshot sumber eksternal, keluaran ML
dokumentasi/     bukti validasi tiap tahap, disaster recovery, verifikasi ML, uji skala dan 5V
tools/           skrip uji skala
laporan/         laporan UAS (Word), presentasi (PowerPoint), dan berkas diagram
Run_*.ps1        skrip penjalan untuk Windows PowerShell
```

## Cara menjalankan

Prasyarat: Docker Desktop (memori minimal 8 GB) dan Windows PowerShell. Jalankan semua perintah dari folder proyek.

```powershell
# 1. Kredensial: salin contoh lalu isi semua nilainya. Jangan pernah upload .env.
copy .env.example .env

# 2. Nyalakan semua layanan. DWH dibangun otomatis dari sql/init saat pertama kali.
docker compose up -d

# 3. Pipeline API -> data lake -> staging -> clean, lalu verifikasi
.\Run_Pipeline.ps1          # diakhiri PIPELINE_VERIFIED_OK

# 4. Muat dimensi dan fakta DWH
.\Run_Load.ps1

# 5. Latih dan evaluasi model
.\Run_ML.ps1                # diakhiri ML_VERIFIED_OK

# 6. Dashboard
.\Run_Dashboard.ps1         # http://localhost:8501

# 7. Backup ke MinIO dan uji restore ke database terpisah
.\Backup_DWH.ps1            # BACKUP_OK
.\Restore_Test.ps1          # RESTORE_VERIFIED_OK
```

Setelah langkah di atas, DAG harian di Airflow menjalankan seluruh tahap secara otomatis.

| Layanan | Alamat |
|---|---|
| Dashboard | http://localhost:8501 |
| Airflow | http://localhost:8080 |
| MinIO console | http://localhost:9001 |
| DWH PostgreSQL | localhost:5433 |

Bila database sudah ada dari versi sebelumnya, jalankan `.\Run_Migrasi.ps1` sebelum langkah 3.

## Hasil utama

| Model (periode uji 20 Jun sampai 31 Okt 2026) | WAPE | MAE | RMSE | R² |
|---|---|---|---|---|
| XGBoost dengan cuaca dan kalender (terpilih) | 31,48% | 2,926 | 5,291 | 0,852 |
| XGBoost tanpa fitur eksternal | 31,53% | 2,931 | 5,316 | 0,851 |
| Rata-rata bergerak 7 hari (MA7) | 35,97% | 3,344 | 6,110 | 0,803 |
| Seasonal naive 7 hari | 43,28% | 4,024 | 7,336 | 0,715 |

- Keunggulan XGBoost atas MA7 bermakna secara statistik (uji bootstrap 2.000 kali) dan konsisten di tiga jendela backtest.
- Pada periode Ramadan dan Lebaran 2026, varian dengan cuaca dan kalender paling akurat (WAPE total harian 21,45% berbanding 26,78% untuk MA7).
- Uji skala: waktu proses naik linear sampai 15 kali data (1,1 juta baris, sekitar 7,5 menit). Batas pertama adalah memori transform di sekitar 1,59 juta baris pada 8 GB.

## Status

| Tahap | Status |
|---|---|
| Ingestion, data lake, staging | Selesai dan terverifikasi |
| Transform dan quality gate | Selesai dan terverifikasi (0 error) |
| DWH dan data mart | Selesai dan terverifikasi (rekonsiliasi baris dan total penjualan cocok) |
| Orkestrasi Airflow | Berjalan harian, retry dan pencatatan aktif |
| Machine learning | Selesai, dilatih ulang otomatis di DAG |
| Dashboard | Selesai, 6 tab |
| Backup dan restore | Terverifikasi |
| Uji skala | Selesai, 1x sampai 15x data |
