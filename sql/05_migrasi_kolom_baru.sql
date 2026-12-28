-- =====================================================================
-- 05: Migrasi NON-DESTRUKTIF untuk database yang sudah dibuat dari DDL lama
--     (menambah kolom jumlah_ditarik dan penjualan_pelanggan, dst).
--     Aman dijalankan berulang. Di database baru semua langkah ini tidak berefek.
--     Tabel dan data lain di database TIDAK disentuh.
-- =====================================================================
ALTER TABLE staging.staging_stok_raw
    ADD COLUMN IF NOT EXISTS jumlah_ditarik text;

ALTER TABLE staging.staging_stok_clean
    ADD COLUMN IF NOT EXISTS jumlah_ditarik integer,
    ADD COLUMN IF NOT EXISTS penjualan_pelanggan integer;

ALTER TABLE dw.fact_stokharian
    ADD COLUMN IF NOT EXISTS jumlah_ditarik integer,
    ADD COLUMN IF NOT EXISTS penjualan_pelanggan integer;

ALTER TABLE dw.fact_kejadianstok
    ADD COLUMN IF NOT EXISTS jumlah_ditarik integer;

ALTER TABLE dw.fact_agregatproduk
    ADD COLUMN IF NOT EXISTS total_ditarik integer,
    ADD COLUMN IF NOT EXISTS total_penjualan_pelanggan integer,
    ADD COLUMN IF NOT EXISTS jumlah_hari_ditarik smallint;

-- Ganti nama kolom tabel prediksi (terjual_* menjadi aktual / prediksi)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = 'dw' AND table_name = 'fact_prediksi_penjualan'
                 AND column_name = 'terjual_aktual') THEN
        ALTER TABLE dw.fact_prediksi_penjualan RENAME COLUMN terjual_aktual TO aktual;
    END IF;
    IF EXISTS (SELECT 1 FROM information_schema.columns
               WHERE table_schema = 'dw' AND table_name = 'fact_prediksi_penjualan'
                 AND column_name = 'terjual_prediksi') THEN
        ALTER TABLE dw.fact_prediksi_penjualan RENAME COLUMN terjual_prediksi TO prediksi;
    END IF;
END $$;
