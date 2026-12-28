BEGIN;

LOCK TABLE staging.staging_master_sku_clean IN SHARE MODE;
LOCK TABLE dw.dim_kategori, dw.dim_lokasisimpan,
           dw.dim_jeniskue, dw.dim_produk IN SHARE ROW EXCLUSIVE MODE;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM staging.staging_master_sku_clean) THEN
        RAISE EXCEPTION 'Master clean kosong; pemuatan dibatalkan';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM dw.dim_jeniskue WHERE jenis_kue_key = -1
    ) THEN
        RAISE EXCEPTION 'Unknown member jenis kue belum tersedia';
    END IF;
    IF EXISTS (
        SELECT 1 FROM staging.staging_master_sku_clean
        WHERE NULLIF(btrim(kategori_produk), '') IS NULL
           OR NULLIF(btrim(lokasi_simpan), '') IS NULL
           OR nama_produk IS NULL
    ) THEN
        RAISE EXCEPTION 'Atribut wajib master belum lengkap';
    END IF;
END $$;

CREATE TEMP TABLE load_batch ON COMMIT DROP AS
WITH baru AS (
    INSERT INTO dw.log_etl
        (nama_proses, status, baris_dibaca)
    SELECT 'load_dimensi_produk_v1', 'BERJALAN', COUNT(*)
    FROM staging.staging_master_sku_clean
    RETURNING batch_id
)
SELECT batch_id FROM baru;

INSERT INTO dw.dim_kategori (kategori_produk)
SELECT DISTINCT kategori_produk
FROM staging.staging_master_sku_clean
ORDER BY kategori_produk
ON CONFLICT (kategori_produk) DO NOTHING;

-- Batas simpan berbeda antarproduk, sehingga tidak diisi per lokasi.
INSERT INTO dw.dim_lokasisimpan (lokasi_simpan, batas_simpan_hari)
SELECT DISTINCT lokasi_simpan, NULL::smallint
FROM staging.staging_master_sku_clean
ORDER BY lokasi_simpan
ON CONFLICT (lokasi_simpan) DO NOTHING;

INSERT INTO dw.dim_jeniskue (jenis_kue)
SELECT DISTINCT jenis_kue
FROM staging.staging_master_sku_clean
WHERE jenis_kue IS NOT NULL
ORDER BY jenis_kue
ON CONFLICT (jenis_kue) DO NOTHING;

INSERT INTO dw.dim_produk (
    sku, nama_produk, ukuran_varian, harga_jual, satuan,
    kategori_key, jenis_kue_key, lokasi_simpan_key, batas_simpan_hari
)
SELECT
    m.sku, m.nama_produk, m.ukuran_varian, m.harga_jual, m.satuan,
    k.kategori_key, COALESCE(j.jenis_kue_key, -1),
    l.lokasi_simpan_key, m.batas_simpan_hari
FROM staging.staging_master_sku_clean m
JOIN dw.dim_kategori k USING (kategori_produk)
JOIN dw.dim_lokasisimpan l USING (lokasi_simpan)
LEFT JOIN dw.dim_jeniskue j USING (jenis_kue)
ORDER BY m.sku
ON CONFLICT (sku) DO UPDATE SET
    nama_produk = EXCLUDED.nama_produk,
    ukuran_varian = EXCLUDED.ukuran_varian,
    harga_jual = EXCLUDED.harga_jual,
    satuan = EXCLUDED.satuan,
    kategori_key = EXCLUDED.kategori_key,
    jenis_kue_key = EXCLUDED.jenis_kue_key,
    lokasi_simpan_key = EXCLUDED.lokasi_simpan_key,
    batas_simpan_hari = EXCLUDED.batas_simpan_hari;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM staging.staging_master_sku_clean m
        LEFT JOIN dw.dim_produk p USING (sku)
        LEFT JOIN dw.dim_kategori k ON k.kategori_key = p.kategori_key
        LEFT JOIN dw.dim_lokasisimpan l
            ON l.lokasi_simpan_key = p.lokasi_simpan_key
        LEFT JOIN dw.dim_jeniskue j ON j.jenis_kue_key = p.jenis_kue_key
        WHERE p.produk_key IS NULL
           OR ROW(p.nama_produk, p.ukuran_varian, p.harga_jual, p.satuan,
                  p.batas_simpan_hari, k.kategori_produk, l.lokasi_simpan)
              IS DISTINCT FROM
              ROW(m.nama_produk, m.ukuran_varian, m.harga_jual, m.satuan,
                  m.batas_simpan_hari, m.kategori_produk, m.lokasi_simpan)
           OR (m.jenis_kue IS NULL AND p.jenis_kue_key <> -1)
           OR (m.jenis_kue IS NOT NULL
               AND j.jenis_kue IS DISTINCT FROM m.jenis_kue)
    ) THEN
        RAISE EXCEPTION 'Validasi dimensi produk gagal';
    END IF;
END $$;

UPDATE dw.log_etl
SET status = 'SUKSES', waktu_selesai = now(),
    baris_dimuat = (SELECT COUNT(*) FROM staging.staging_master_sku_clean),
    baris_ditandai = 0
WHERE batch_id = (SELECT batch_id FROM load_batch);

COMMIT;

SELECT
    COUNT(*) AS produk_sumber,
    COUNT(p.produk_key) AS produk_termuat,
    COUNT(*) FILTER (WHERE p.jenis_kue_key = -1) AS jenis_belum_dipetakan
FROM staging.staging_master_sku_clean m
LEFT JOIN dw.dim_produk p USING (sku);

SELECT p.sku, p.nama_produk, k.kategori_produk,
       l.lokasi_simpan, p.batas_simpan_hari, p.satuan
FROM dw.dim_produk p
JOIN dw.dim_kategori k USING (kategori_key)
JOIN dw.dim_lokasisimpan l USING (lokasi_simpan_key)
WHERE p.sku IN (SELECT sku FROM staging.staging_master_sku_clean)
ORDER BY p.sku
LIMIT 5;
