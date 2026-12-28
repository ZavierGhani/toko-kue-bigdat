-- =====================================================================
-- 03: Data Mart (schema mart) = view di atas DWH, dibaca dashboard dan ML
-- Catatan definisi:
--   terjual             = kolom Majoo (penjualan pelanggan + produk ditarik)
--   jumlah_ditarik      = produk ditarik karena melewati batas simpan
--   penjualan_pelanggan = terjual - jumlah_ditarik (permintaan pelanggan, target ML)
-- =====================================================================

-- Hapus view lama dulu: CREATE OR REPLACE VIEW tidak bisa mengubah urutan atau nama
-- kolom view yang sudah ada. Aman karena view tidak menyimpan data dan tidak saling bergantung.
DROP VIEW IF EXISTS mart.v_produksi_vs_penjualan;
DROP VIEW IF EXISTS mart.v_produk_habis_ditarik;
DROP VIEW IF EXISTS mart.v_tren_mingguan;
DROP VIEW IF EXISTS mart.v_stok_vs_cuaca_kalender;
DROP VIEW IF EXISTS mart.v_risiko_kedaluwarsa;
DROP VIEW IF EXISTS mart.v_kualitas_data;
DROP VIEW IF EXISTS mart.v_riwayat_kualitas_data;
DROP VIEW IF EXISTS mart.v_ml_dataset;
DROP VIEW IF EXISTS mart.v_evaluasi_produksi_produk;

-- 1. Produksi vs Penjualan per produk per hari
CREATE OR REPLACE VIEW mart.v_produksi_vs_penjualan AS
SELECT t.tanggal, t.nama_hari, p.sku, p.nama_produk, k.kategori_produk,
       f.stok_awal, f.masuk AS produksi, f.terjual, f.jumlah_ditarik,
       f.penjualan_pelanggan, f.stok_akhir_sistem,
       f.selisih_produksi_jual, f.sell_through, f.flag_habis
FROM dw.fact_stokharian f
JOIN dw.dim_tanggal  t ON t.tanggal_key = f.tanggal_key
JOIN dw.dim_produk   p ON p.produk_key  = f.produk_key
JOIN dw.dim_kategori k ON k.kategori_key = p.kategori_key;

-- 2. Kejadian stok: habis dan produk ditarik
CREATE OR REPLACE VIEW mart.v_produk_habis_ditarik AS
SELECT t.tanggal, p.sku, p.nama_produk, k.kategori_produk,
       j.kode_kejadian, j.batas_bawah_permintaan,
       e.stok_awal, e.masuk, e.terjual, e.jumlah_ditarik, e.stok_akhir_sistem
FROM dw.fact_kejadianstok e
JOIN dw.dim_tanggal       t ON t.tanggal_key = e.tanggal_key
JOIN dw.dim_produk        p ON p.produk_key  = e.produk_key
JOIN dw.dim_kategori      k ON k.kategori_key = p.kategori_key
JOIN dw.dim_jeniskejadian j ON j.jenis_kejadian_key = e.jenis_kejadian_key;

-- 3. Tren mingguan per produk
CREATE OR REPLACE VIEW mart.v_tren_mingguan AS
SELECT m.tahun_iso, m.minggu_iso, m.tanggal_awal, m.tanggal_akhir,
       p.sku, p.nama_produk, k.kategori_produk,
       a.hari_tercatat, a.stok_awal_minggu, a.total_masuk, a.total_terjual,
       a.total_ditarik, a.total_penjualan_pelanggan, a.rata_terjual_per_hari,
       a.jumlah_hari_ditarik, a.jumlah_hari_habis,
       a.sell_through_mingguan
FROM dw.fact_agregatproduk a
JOIN dw.dim_minggu   m ON m.minggu_key = a.minggu_key
JOIN dw.dim_produk   p ON p.produk_key = a.produk_key
JOIN dw.dim_kategori k ON k.kategori_key = p.kategori_key;

-- 4. Stok vs cuaca dan kalender (agregat harian toko)
CREATE OR REPLACE VIEW mart.v_stok_vs_cuaca_kalender AS
SELECT t.tanggal, t.nama_hari, t.is_weekend, t.is_libur_sekolah,
       l.is_libur_nasional, l.nama_libur, u.is_masa_ujian, u.jenis_ujian,
       c.kondisi_cuaca, w.tempmax, w.tempmin, w.humidity, w.precip, w.precip_hours,
       SUM(f.masuk)               AS total_masuk,
       SUM(f.terjual)             AS total_terjual,
       SUM(f.jumlah_ditarik)      AS total_ditarik,
       SUM(f.penjualan_pelanggan) AS total_penjualan_pelanggan,
       SUM(f.stok_akhir_sistem)   AS total_stok_akhir,
       ROUND(SUM(f.penjualan_pelanggan)::numeric
             / NULLIF(SUM(f.stok_awal + f.masuk), 0), 4) AS sell_through_harian
FROM dw.fact_stokharian f
JOIN dw.dim_tanggal t ON t.tanggal_key = f.tanggal_key
LEFT JOIN dw.dim_libur        l ON l.libur_key = t.libur_key
LEFT JOIN dw.dim_ujian        u ON u.ujian_key = t.ujian_key
LEFT JOIN dw.fact_cuacaharian w ON w.tanggal_key = t.tanggal_key
LEFT JOIN dw.dim_kondisicuaca c ON c.kondisi_cuaca_key = w.kondisi_cuaca_key
GROUP BY t.tanggal, t.nama_hari, t.is_weekend, t.is_libur_sekolah,
         l.is_libur_nasional, l.nama_libur, u.is_masa_ujian, u.jenis_ujian,
         c.kondisi_cuaca, w.tempmax, w.tempmin, w.humidity, w.precip, w.precip_hours;

-- 5. Risiko kedaluwarsa (indikasi): stok akhir hari terakhir dibanding rata-rata
--    penjualan pelanggan 7 hari terakhir dan batas simpan (3 hari etalase, 5 hari chiller)
CREATE OR REPLACE VIEW mart.v_risiko_kedaluwarsa AS
WITH akhir AS (
    SELECT MAX(t.tanggal) AS tgl
    FROM dw.fact_stokharian f
    JOIN dw.dim_tanggal t ON t.tanggal_key = f.tanggal_key
),
rata AS (
    SELECT f.produk_key,
           AVG(f.penjualan_pelanggan)::numeric(10,2) AS rata_penjualan_7hari,
           SUM(f.jumlah_ditarik)                     AS total_ditarik_7hari
    FROM dw.fact_stokharian f
    JOIN dw.dim_tanggal t ON t.tanggal_key = f.tanggal_key
    CROSS JOIN akhir
    WHERE t.tanggal > akhir.tgl - 7
    GROUP BY f.produk_key
)
SELECT p.sku, p.nama_produk, ls.lokasi_simpan, ls.batas_simpan_hari,
       f.stok_akhir_sistem, r.rata_penjualan_7hari, r.total_ditarik_7hari,
       CASE WHEN f.stok_akhir_sistem > 0 AND r.rata_penjualan_7hari > 0
            THEN ROUND(f.stok_akhir_sistem / r.rata_penjualan_7hari, 1) END AS perkiraan_hari_habis,
       (f.stok_akhir_sistem > 0
        AND (r.rata_penjualan_7hari IS NULL OR r.rata_penjualan_7hari = 0
             OR f.stok_akhir_sistem / r.rata_penjualan_7hari > ls.batas_simpan_hari)) AS berisiko_kedaluwarsa
FROM dw.fact_stokharian f
JOIN dw.dim_tanggal t       ON t.tanggal_key = f.tanggal_key
JOIN akhir                  ON akhir.tgl = t.tanggal
JOIN dw.dim_produk p        ON p.produk_key = f.produk_key
JOIN dw.dim_jeniskue jk     ON jk.jenis_kue_key = p.jenis_kue_key
JOIN dw.dim_lokasisimpan ls ON ls.lokasi_simpan_key = jk.lokasi_simpan_key
LEFT JOIN rata r            ON r.produk_key = f.produk_key;

-- 6. Kualitas data: jumlah baris bermasalah per aturan
-- Disaring ke batch snapshot clean yang aktif, yaitu data yang benar-benar termuat di DWH.
-- Tanpa saringan ini, penolakan dari transform yang gagal ikut terhitung selamanya.
CREATE OR REPLACE VIEW mart.v_kualitas_data AS
SELECT r.kode_aturan, r.sumber, COUNT(*) AS jumlah_baris,
       MIN(r.waktu_catat) AS pertama_dicatat, MAX(r.waktu_catat) AS terakhir_dicatat
  FROM staging.staging_reject_log r
 WHERE r.batch_id = (SELECT batch_id FROM staging.clean_snapshot WHERE singleton)
 GROUP BY r.kode_aturan, r.sumber;

-- Riwayat seluruh batch, termasuk yang gagal, sebagai jejak audit quality gate.
CREATE OR REPLACE VIEW mart.v_riwayat_kualitas_data AS
SELECT r.batch_id, tr.status AS status_transform,
       (r.batch_id = (SELECT batch_id FROM staging.clean_snapshot WHERE singleton)) AS batch_aktif,
       r.kode_aturan, r.sumber, COUNT(*) AS jumlah_baris,
       MIN(r.waktu_catat) AS pertama_dicatat, MAX(r.waktu_catat) AS terakhir_dicatat
  FROM staging.staging_reject_log r
  LEFT JOIN staging.transform_run tr ON tr.batch_id = r.batch_id
 GROUP BY r.batch_id, tr.status, r.kode_aturan, r.sumber;

-- 7. Dataset untuk Machine Learning (grain: produk x hari).
--    Target = penjualan_pelanggan. Fitur lag dan rolling dibuat di kode Python.
CREATE OR REPLACE VIEW mart.v_ml_dataset AS
SELECT t.tanggal, p.sku, p.nama_produk, k.kategori_produk, ls.lokasi_simpan,
       ls.batas_simpan_hari, p.harga_jual,
       f.stok_awal, f.masuk, f.terjual, f.jumlah_ditarik, f.penjualan_pelanggan,
       f.flag_habis,
       t.hari_dalam_minggu, t.hari_dalam_bulan, t.is_weekend, t.is_libur_sekolah,
       l.is_libur_nasional, u.is_masa_ujian,
       w.tempmax, w.tempmin, w.humidity, w.precip, w.precip_hours
FROM dw.fact_stokharian f
JOIN dw.dim_tanggal t       ON t.tanggal_key = f.tanggal_key
JOIN dw.dim_produk p        ON p.produk_key = f.produk_key
JOIN dw.dim_kategori k      ON k.kategori_key = p.kategori_key
JOIN dw.dim_jeniskue jk     ON jk.jenis_kue_key = p.jenis_kue_key
JOIN dw.dim_lokasisimpan ls ON ls.lokasi_simpan_key = jk.lokasi_simpan_key
LEFT JOIN dw.dim_libur l    ON l.libur_key = t.libur_key
LEFT JOIN dw.dim_ujian u    ON u.ujian_key = t.ujian_key
LEFT JOIN dw.fact_cuacaharian w ON w.tanggal_key = t.tanggal_key
WHERE f.produk_key <> -1;

-- 8. Evaluasi produksi per produk (untuk halaman dashboard "Evaluasi Produksi").
--    Label memakai AMBANG AWAL (asumsi, sesuaikan setelah melihat data):
--      kelebihan  : produk ditarik >= 10% dari total produksi
--      kurang     : habis di >= 30% hari tercatat dan tidak pernah ditarik
--      pas        : selain itu
-- Definisi mengikuti laporan Visualisasi Data:
--   persen ditarik  = ditarik / produksi
--   sering habis    = habis pada minimal 15% hari buka
--   hari buka       = hari ketika toko buka; hari toko tutup (seluruh produk tanpa produksi
--                     dan tanpa penjualan, yaitu Idulfitri dan Iduladha) tidak dihitung
--   sell-through    = penjualan pelanggan / (stok awal hari pertama + produksi)
-- Status: kelebihan bila ditarik >= 10% produksi, kurang bila sering habis, keduanya bila memenuhi
-- dua syarat itu sekaligus (produksi tidak stabil). Persen ditulis sebagai pecahan (0,1585 = 15,85%).
CREATE OR REPLACE VIEW mart.v_evaluasi_produksi_produk AS
WITH tutup AS (
    SELECT tanggal_key FROM dw.fact_stokharian
     GROUP BY tanggal_key HAVING SUM(masuk) = 0 AND SUM(penjualan_pelanggan) = 0
), per AS (
    SELECT p.sku, p.nama_produk, k.kategori_produk,
           COUNT(*)                                                         AS hari_tercatat,
           COUNT(*) FILTER (WHERE f.tanggal_key NOT IN (SELECT tanggal_key FROM tutup)) AS hari_buka,
           SUM(f.masuk)                                                     AS total_produksi,
           SUM(f.penjualan_pelanggan)                                       AS total_penjualan_pelanggan,
           SUM(f.jumlah_ditarik)                                            AS total_ditarik,
           SUM(CASE WHEN f.flag_habis THEN 1 ELSE 0 END)                    AS jumlah_hari_habis,
           (ARRAY_AGG(f.stok_awal ORDER BY f.tanggal_key))[1]               AS stok_awal_pertama
      FROM dw.fact_stokharian f
      JOIN dw.dim_produk   p ON p.produk_key = f.produk_key
      JOIN dw.dim_kategori k ON k.kategori_key = p.kategori_key
     WHERE f.produk_key <> -1
     GROUP BY p.sku, p.nama_produk, k.kategori_produk
), ukur AS (
    SELECT per.*,
           total_ditarik::numeric / NULLIF(total_produksi, 0)       AS r_ditarik,
           jumlah_hari_habis::numeric / NULLIF(hari_buka, 0)        AS r_habis
      FROM per
)
SELECT sku, nama_produk, kategori_produk, hari_tercatat, total_produksi, total_penjualan_pelanggan,
       total_ditarik,
       ROUND(r_ditarik, 4)                                                       AS persen_ditarik,
       jumlah_hari_habis,
       ROUND(r_habis, 4)                                                         AS persen_hari_habis,
       ROUND(total_penjualan_pelanggan::numeric / NULLIF(stok_awal_pertama + total_produksi, 0), 4) AS sell_through,
       CASE
         WHEN r_ditarik >= 0.10 AND r_habis >= 0.15 THEN 'kelebihan dan sering habis'
         WHEN r_ditarik >= 0.10 THEN 'cenderung kelebihan'
         WHEN r_habis   >= 0.15 THEN 'cenderung kurang'
         ELSE 'cukup pas'
       END                                                                       AS status_produksi,
       hari_buka
  FROM ukur;
