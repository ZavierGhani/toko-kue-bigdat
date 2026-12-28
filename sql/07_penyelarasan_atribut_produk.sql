BEGIN;

ALTER TABLE dw.dim_produk
    ADD COLUMN IF NOT EXISTS lokasi_simpan_key integer
        REFERENCES dw.dim_lokasisimpan(lokasi_simpan_key),
    ADD COLUMN IF NOT EXISTS batas_simpan_hari smallint
        CHECK (batas_simpan_hari > 0);

COMMENT ON COLUMN dw.dim_produk.lokasi_simpan_key
    IS 'Lokasi simpan produk sesuai master SKU.';

COMMENT ON COLUMN dw.dim_produk.batas_simpan_hari
    IS 'Batas simpan per SKU, bukan nilai tunggal per lokasi.';

COMMIT;

SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'dw'
  AND table_name = 'dim_produk'
  AND column_name IN (
      'lokasi_simpan_key',
      'batas_simpan_hari'
  )
ORDER BY column_name;