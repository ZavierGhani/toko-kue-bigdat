BEGIN;

-- Siapkan atribut Ramadan dan dasar penetapan libur sekolah.
ALTER TABLE staging.staging_kalender_clean
    ADD COLUMN IF NOT EXISTS is_ramadhan boolean,
    ADD COLUMN IF NOT EXISTS dasar_libur_sekolah text;

ALTER TABLE dw.dim_tanggal
    ADD COLUMN IF NOT EXISTS is_ramadhan boolean,
    ADD COLUMN IF NOT EXISTS dasar_libur_sekolah text;

COMMENT ON COLUMN dw.dim_tanggal.is_ramadhan
    IS 'Penanda bulan Ramadan berdasarkan tanggal pemerintah.';

COMMENT ON COLUMN dw.dim_tanggal.dasar_libur_sekolah
    IS 'Membedakan sumber kalender sekolah dan asumsi Ramadan libur.';

-- Susunan kolom berubah karena fitur ujian dihentikan.
-- View tidak menyimpan data. Tidak menggunakan CASCADE.
DROP VIEW IF EXISTS mart.v_ml_dataset RESTRICT;
DROP VIEW IF EXISTS mart.v_stok_vs_cuaca_kalender RESTRICT;

-- Agregat harian dipisahkan berdasarkan satuan produk.
CREATE VIEW mart.v_stok_vs_cuaca_kalender AS
SELECT
    t.tanggal, t.nama_hari, t.is_weekend,
    t.is_libur_sekolah, t.is_ramadhan,
    t.dasar_libur_sekolah, t.is_cuti_bersama,
    l.is_libur_nasional, l.nama_libur,
    c.kondisi_cuaca,
    w.tempmax, w.tempmin, w.humidity, w.precip, w.precip_hours,
    p.satuan,
    SUM(f.masuk) AS total_masuk,
    SUM(f.terjual) AS total_terjual,
    SUM(f.jumlah_ditarik) AS total_ditarik,
    SUM(f.penjualan_pelanggan) AS total_penjualan_pelanggan,
    SUM(f.stok_akhir_sistem) AS total_stok_akhir,
    ROUND(
        SUM(f.penjualan_pelanggan)::numeric
        / NULLIF(SUM(f.stok_awal + f.masuk), 0), 4
    ) AS sell_through_harian
FROM dw.fact_stokharian f
JOIN dw.dim_tanggal t ON t.tanggal_key = f.tanggal_key
JOIN dw.dim_produk p ON p.produk_key = f.produk_key
LEFT JOIN dw.dim_libur l ON l.libur_key = t.libur_key
LEFT JOIN dw.fact_cuacaharian w ON w.tanggal_key = t.tanggal_key
LEFT JOIN dw.dim_kondisicuaca c
    ON c.kondisi_cuaca_key = w.kondisi_cuaca_key
GROUP BY
    t.tanggal, t.nama_hari, t.is_weekend,
    t.is_libur_sekolah, t.is_ramadhan,
    t.dasar_libur_sekolah, t.is_cuti_bersama,
    l.is_libur_nasional, l.nama_libur,
    c.kondisi_cuaca,
    w.tempmax, w.tempmin, w.humidity, w.precip, w.precip_hours,
    p.satuan;

-- Sumber persiapan fitur ML. Tidak menggunakan fitur ujian.
CREATE VIEW mart.v_ml_dataset AS
SELECT
    t.tanggal,
    p.sku, p.nama_produk, k.kategori_produk,
    ls.lokasi_simpan, p.batas_simpan_hari,
    p.harga_jual, p.satuan,
    f.penjualan_pelanggan,
    f.jumlah_ditarik,
    f.flag_habis,
    t.hari_dalam_minggu, t.hari_dalam_bulan,
    t.is_weekend, t.is_libur_sekolah,
    t.is_ramadhan, t.dasar_libur_sekolah,
    t.is_cuti_bersama, l.is_libur_nasional,
    w.tempmax, w.tempmin, w.humidity, w.precip, w.precip_hours
FROM dw.fact_stokharian f
JOIN dw.dim_tanggal t ON t.tanggal_key = f.tanggal_key
JOIN dw.dim_produk p ON p.produk_key = f.produk_key
JOIN dw.dim_kategori k ON k.kategori_key = p.kategori_key
LEFT JOIN dw.dim_lokasisimpan ls
    ON ls.lokasi_simpan_key = p.lokasi_simpan_key
LEFT JOIN dw.dim_libur l ON l.libur_key = t.libur_key
LEFT JOIN dw.fact_cuacaharian w
    ON w.tanggal_key = t.tanggal_key
WHERE f.produk_key <> -1;

COMMENT ON VIEW mart.v_ml_dataset IS
    'Target penjualan_pelanggan. Jumlah_ditarik untuk pembuatan lag; '
    'flag_habis untuk evaluasi/diagnostik, '
    'bukan fitur hari target. Fitur ujian dihentikan.';

COMMIT;

-- Periksa bahwa atribut baru tersedia dan fitur ujian tidak muncul.
SELECT table_name, column_name
FROM information_schema.columns
WHERE table_schema = 'mart'
  AND table_name IN (
      'v_ml_dataset',
      'v_stok_vs_cuaca_kalender'
  )
  AND column_name IN (
      'is_masa_ujian', 'jenis_ujian',
      'is_libur_sekolah', 'is_ramadhan', 'satuan'
  )
ORDER BY table_name, column_name;