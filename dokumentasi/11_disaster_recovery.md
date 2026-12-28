# Disaster Recovery: backup dan restore DWH

## Cakupan
- Yang dicadangkan: seluruh database `olilacakes_dwh` (skema `staging`, `dw`, `mart`) dengan `pg_dump -Fc`.
- Lokasi cadangan: MinIO, bucket `backup`, awalan `olilacakes/dwh/`. Tiap dump punya checksum SHA-256 dan berkas `.counts.txt` berisi jumlah baris tabel kunci saat backup.
- Data lake mentah (bucket `raw`, `archive`) tidak ikut dump; berkas sumber juga ada di `data/raw_sources`. Volume MinIO sendiri tidak dicadangkan oleh prosedur ini.

## Backup
```powershell
.\Backup_DWH.ps1
```
Langkah: pg_dump, cek integritas (`pg_restore --list`), hitung baris, unggah ke MinIO, verifikasi ukuran. Akhir yang diharapkan: `BACKUP_OK dwh_<waktu>.dump`.

## Uji restore (tidak menyentuh database produksi)
```powershell
.\Restore_Test.ps1
```
Backup terbaru diambil dari MinIO (checksum diverifikasi), dipulihkan ke database terpisah `olilacakes_restore_test`, lalu jumlah barisnya dibandingkan dengan catatan saat backup. Akhir yang diharapkan: `RESTORE_VERIFIED_OK`. Database uji dihapus setelah selesai (`-KeepTestDb` untuk menyimpannya).

## Pemulihan produksi (bencana sungguhan, manual)
1. Hentikan penulis: `docker compose stop airflow`.
2. Ambil dump dari MinIO: `docker compose exec -T airflow python /opt/airflow/src/backup_restore.py fetch-latest /opt/airflow/data/backup_staging`.
3. Salin ke container database dan pulihkan ke database baru, periksa jumlah barisnya, baru ganti nama database. Jangan menimpa database yang masih ada sebelum hasil pulihan diperiksa.
4. Jalankan `docker compose start airflow`, lalu trigger DAG `olilacakes_pipeline` untuk memastikan alur normal.

## RPO dan RTO (jujur)
- RPO: sama dengan jarak antar backup. Backup dijalankan manual atau dijadwalkan di luar Airflow; belum ada jadwal otomatis kecuali kamu menambahkannya.
- RTO: restore uji pada data ini selesai dalam hitungan menit; waktu pastinya dicatat saat `Restore_Test.ps1` dijalankan.
