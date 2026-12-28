BEGIN;

-- Risiko kedaluwarsa: batas simpan mengikuti SKU.
CREATE OR REPLACE VIEW mart.v_risiko_kedaluwarsa AS
WITH akhir AS (
    SELECT MAX(t.tanggal) AS tgl
    FROM dw.fact_stokharian f
    JOIN dw.dim_tanggal t
      ON t.tanggal_key = f.tanggal_key
),
rata AS (
    SELECT
        f.produk_key,
        AVG(f.penjualan_pelanggan)::numeric(10,2)
            AS rata_penjualan_7hari,
        SUM(f.jumlah_ditarik) AS total_ditarik_7hari
    FROM dw.fact_stokharian f
    JOIN dw.dim_tanggal t
      ON t.tanggal_key = f.tanggal_key
    CROSS JOIN akhir
    WHERE t.tanggal > akhir.tgl - 7
    GROUP BY f.produk_key
)
SELECT
    p.sku,
    p.nama_produk,
    ls.lokasi_simpan,
    p.batas_simpan_hari,
    f.stok_akhir_sistem,
    r.rata_penjualan_7hari,
    r.total_ditarik_7hari,
    CASE
        WHEN f.stok_akhir_sistem > 0
         AND r.rata_penjualan_7hari > 0
        THEN ROUND(
            f.stok_akhir_sistem / r.rata_penjualan_7hari, 1
        )
    END AS perkiraan_hari_habis,
    CASE
        WHEN f.stok_akhir_sistem IS NULL
          OR p.batas_simpan_hari IS NULL
          OR r.rata_penjualan_7hari IS NULL
        THEN NULL
        ELSE
            f.stok_akhir_sistem > 0
            AND (
                r.rata_penjualan_7hari = 0
                OR f.stok_akhir_sistem
                   / NULLIF(r.rata_penjualan_7hari, 0)
                   > p.batas_simpan_hari
            )
    END AS berisiko_kedaluwarsa
FROM dw.fact_stokharian f
JOIN dw.dim_tanggal t
  ON t.tanggal_key = f.tanggal_key
JOIN akhir
  ON akhir.tgl = t.tanggal
JOIN dw.dim_produk p
  ON p.produk_key = f.produk_key
LEFT JOIN dw.dim_lokasisimpan ls
  ON ls.lokasi_simpan_key = p.lokasi_simpan_key
LEFT JOIN rata r
  ON r.produk_key = f.produk_key;

-- Dataset analitik: lokasi dan batas simpan mengikuti produk.
-- Pemilihan fitur model dilakukan terpisah saat feature engineering.
CREATE OR REPLACE VIEW mart.v_ml_dataset AS
SELECT
    t.tanggal,
    p.sku,
    p.nama_produk,
    k.kategori_produk,
    ls.lokasi_simpan,
    p.batas_simpan_hari,
    p.harga_jual,
    f.stok_awal,
    f.masuk,
    f.terjual,
    f.jumlah_ditarik,
    f.penjualan_pelanggan,
    f.flag_habis,
    t.hari_dalam_minggu,
    t.hari_dalam_bulan,
    t.is_weekend,
    t.is_libur_sekolah,
    l.is_libur_nasional,
    u.is_masa_ujian,
    w.tempmax,
    w.tempmin,
    w.humidity,
    w.precip,
    w.precip_hours
FROM dw.fact_stokharian f
JOIN dw.dim_tanggal t
  ON t.tanggal_key = f.tanggal_key
JOIN dw.dim_produk p
  ON p.produk_key = f.produk_key
JOIN dw.dim_kategori k
  ON k.kategori_key = p.kategori_key
LEFT JOIN dw.dim_lokasisimpan ls
  ON ls.lokasi_simpan_key = p.lokasi_simpan_key
LEFT JOIN dw.dim_libur l
  ON l.libur_key = t.libur_key
LEFT JOIN dw.dim_ujian u
  ON u.ujian_key = t.ujian_key
LEFT JOIN dw.fact_cuacaharian w
  ON w.tanggal_key = t.tanggal_key
WHERE f.produk_key <> -1;

COMMIT;