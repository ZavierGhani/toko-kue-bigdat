-- =====================================================================
-- Inisialisasi DWH pada volume kosong. Dijalankan otomatis oleh image postgres,
-- hanya sekali, saat database pertama kali dibuat.
-- Urutan ini menghasilkan struktur yang sama dengan DWH yang sedang berjalan:
--   skema dasar -> tabel audit dan kolom tambahan -> migrasi -> view mart.
-- Berkas pemuatan data (11, 12) dan pemeriksaan (14, 15) tidak dijalankan di sini
-- karena database baru belum berisi data. Keduanya dijalankan oleh pipeline.
-- =====================================================================
\set ON_ERROR_STOP on
\i /sql/01_schemas_staging.sql
\i /sql/02_dw.sql
\i /sql/04_seed.sql
\i /sql/05_ingestion_audit.sql
\i /sql/05_migrasi_kolom_baru.sql
\i /sql/06_transform_quality.sql
\i /sql/07_penyelarasan_atribut_produk.sql
\i /sql/10_migrasi_hapus_stok_negatif_cuaca_openmeteo.sql
\i /sql/03_mart.sql
\i /sql/08_penyelarasan_mart_produk.sql
\i /sql/09_penyelarasan_kalender_mart.sql
\i /sql/13_mart_prediksi.sql
