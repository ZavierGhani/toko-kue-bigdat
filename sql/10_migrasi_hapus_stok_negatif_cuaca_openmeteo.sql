-- =====================================================================
-- 10: Migrasi database yang sudah ada
--   (a) menghapus konsep stok negatif (flag, kejadian, kolom agregat)
--   (b) mengganti precipcover (Visual Crossing) dengan precip_hours (Open-Meteo)
-- Aman dijalankan berulang. Tidak ada DROP SCHEMA/TABLE dan tidak ada
-- penghapusan data stok. Fakta DWH belum dimuat saat migrasi ini dibuat;
-- jika ternyata sudah berisi data cuaca, migrasi berhenti dan tidak mengubah apa pun.
-- Setelah file ini, jalankan ulang 03, 08, 09 (dikerjakan oleh Run_Migrasi.ps1).
-- =====================================================================
BEGIN;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_schema='dw'
             AND table_name='fact_cuacaharian' AND column_name='precipcover')
     AND EXISTS (SELECT 1 FROM dw.fact_cuacaharian LIMIT 1) THEN
    RAISE EXCEPTION 'fact_cuacaharian sudah berisi data; migrasi dihentikan untuk ditinjau';
  END IF;
END $$;

-- View mart bergantung pada kolom yang akan dihapus; view tidak menyimpan data.
DROP VIEW IF EXISTS mart.v_produksi_vs_penjualan;
DROP VIEW IF EXISTS mart.v_produk_habis_stok_negatif;
DROP VIEW IF EXISTS mart.v_produk_habis_ditarik;
DROP VIEW IF EXISTS mart.v_tren_mingguan;
DROP VIEW IF EXISTS mart.v_stok_vs_cuaca_kalender;
DROP VIEW IF EXISTS mart.v_risiko_kedaluwarsa;
DROP VIEW IF EXISTS mart.v_kualitas_data;
DROP VIEW IF EXISTS mart.v_ml_dataset;
DROP VIEW IF EXISTS mart.v_evaluasi_produksi_produk;

-- (a) stok negatif
ALTER TABLE staging.staging_stok_clean DROP COLUMN IF EXISTS flag_stok_negatif;
ALTER TABLE dw.fact_stokharian         DROP COLUMN IF EXISTS flag_stok_negatif;
ALTER TABLE dw.fact_agregatproduk      DROP COLUMN IF EXISTS jumlah_hari_stok_negatif;
DELETE FROM dw.fact_kejadianstok
 WHERE jenis_kejadian_key IN (SELECT jenis_kejadian_key FROM dw.dim_jeniskejadian WHERE kode_kejadian='STOK_NEGATIF');
DELETE FROM dw.dim_jeniskejadian WHERE kode_kejadian='STOK_NEGATIF';
COMMENT ON COLUMN dw.dim_jeniskejadian.kode_kejadian IS 'HABIS / DITARIK';

-- (b) cuaca Open-Meteo
ALTER TABLE staging.staging_cuaca_raw   ADD COLUMN IF NOT EXISTS precip_hours text;
ALTER TABLE staging.staging_cuaca_clean ADD COLUMN IF NOT EXISTS precip_hours numeric(5,2);
ALTER TABLE staging.staging_cuaca_clean DROP COLUMN IF EXISTS precipcover;
ALTER TABLE dw.fact_cuacaharian         ADD COLUMN IF NOT EXISTS precip_hours numeric(5,2);
ALTER TABLE dw.fact_cuacaharian         DROP COLUMN IF EXISTS precipcover;

COMMIT;
