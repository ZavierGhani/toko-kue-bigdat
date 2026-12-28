-- =====================================================================
-- Angka untuk insight dan rekomendasi laporan. Hanya membaca (SELECT), tidak mengubah data.
-- Hari toko tutup (seluruh produk tanpa produksi dan tanpa penjualan) tidak dihitung pada
-- perbandingan per hari, sama seperti di dashboard.
-- Jalankan:  Get-Content -Raw sql\17_angka_insight.sql | docker compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
-- =====================================================================
\pset footer off
\echo '=== 0. RINGKASAN'
SELECT count(*) AS baris, count(DISTINCT sku) AS sku, count(DISTINCT tanggal) AS hari,
       sum(produksi) AS produksi, sum(terjual) AS terjual, sum(penjualan_pelanggan) AS penjualan,
       sum(jumlah_ditarik) AS ditarik,
       round(100.0 * sum(jumlah_ditarik) / nullif(sum(produksi), 0), 1) AS pct_ditarik_dari_produksi,
       sum(flag_habis::int) AS kejadian_habis
  FROM mart.v_produksi_vs_penjualan;

\echo '=== 1a. PENARIKAN PER KATEGORI (unit dan nilai pada harga jual)'
WITH h AS (SELECT sku, max(harga_jual) AS harga FROM mart.v_ml_dataset GROUP BY sku)
SELECT p.kategori_produk, sum(p.jumlah_ditarik) AS ditarik,
       round(100.0 * sum(p.jumlah_ditarik) / sum(sum(p.jumlah_ditarik)) OVER (), 1) AS pct_dari_semua_ditarik,
       round(100.0 * sum(p.jumlah_ditarik) / nullif(sum(p.produksi), 0), 1) AS pct_ditarik_dari_produksi,
       round(sum(p.jumlah_ditarik * h.harga) / 1e6, 1) AS nilai_juta_rp
  FROM mart.v_produksi_vs_penjualan p JOIN h USING (sku)
 GROUP BY 1 ORDER BY ditarik DESC;

\echo '=== 1b. LIMA PRODUK PALING BANYAK DITARIK'
WITH h AS (SELECT sku, max(harga_jual) AS harga FROM mart.v_ml_dataset GROUP BY sku),
     p AS (SELECT sku, nama_produk, kategori_produk, sum(jumlah_ditarik) AS ditarik, sum(produksi) AS produksi
             FROM mart.v_produksi_vs_penjualan GROUP BY 1, 2, 3)
SELECT p.sku, p.nama_produk, p.kategori_produk, p.ditarik,
       round(100.0 * p.ditarik / nullif(p.produksi, 0), 1) AS pct_ditarik_dari_produksi,
       round(100.0 * p.ditarik / sum(p.ditarik) OVER (), 1) AS pct_dari_semua_ditarik,
       round(p.ditarik * h.harga / 1e6, 1) AS nilai_juta_rp
  FROM p JOIN h USING (sku) ORDER BY p.ditarik DESC LIMIT 5;

\echo '=== 2. LIMA PRODUK PALING SERING HABIS (persen dari hari buka)'
SELECT sku, nama_produk, kategori_produk, jumlah_hari_habis, round(100 * persen_hari_habis, 1) AS pct_hari_buka_habis,
       total_ditarik, status_produksi
  FROM mart.v_evaluasi_produksi_produk ORDER BY jumlah_hari_habis DESC LIMIT 5;
SELECT count(*) FILTER (WHERE persen_hari_habis >= 0.15) AS produk_sering_habis,
       count(*) FILTER (WHERE status_produksi = 'kelebihan dan sering habis') AS produk_kelebihan_dan_sering_habis,
       count(*) FILTER (WHERE status_produksi = 'cenderung kelebihan') AS produk_kelebihan,
       count(*) FILTER (WHERE status_produksi = 'cenderung kurang') AS produk_kurang,
       count(*) FILTER (WHERE status_produksi = 'cukup pas') AS produk_pas
  FROM mart.v_evaluasi_produksi_produk;

\echo '=== 3a. KELEBIHAN PRODUKSI PER HARI DALAM MINGGU (persen produksi tidak terjual)'
WITH tutup AS (SELECT tanggal FROM mart.v_produksi_vs_penjualan GROUP BY 1
                HAVING sum(produksi) = 0 AND sum(penjualan_pelanggan) = 0)
SELECT nama_hari, round(avg(sum_prod), 0) AS rata_produksi_per_hari, round(avg(sum_jual), 0) AS rata_penjualan_per_hari,
       round(100.0 * sum(sum_prod - sum_jual) / sum(sum_prod), 1) AS pct_kelebihan
  FROM (SELECT tanggal, nama_hari, sum(produksi) AS sum_prod, sum(penjualan_pelanggan) AS sum_jual
          FROM mart.v_produksi_vs_penjualan WHERE tanggal NOT IN (SELECT tanggal FROM tutup) GROUP BY 1, 2) d
 GROUP BY nama_hari ORDER BY min(extract(isodow FROM tanggal));

\echo '=== 3b. LIMA PASANGAN KATEGORI x HARI DENGAN KELEBIHAN TERBESAR'
WITH tutup AS (SELECT tanggal FROM mart.v_produksi_vs_penjualan GROUP BY 1
                HAVING sum(produksi) = 0 AND sum(penjualan_pelanggan) = 0)
SELECT kategori_produk, nama_hari, sum(produksi) AS produksi,
       round(100.0 * sum(produksi - penjualan_pelanggan) / nullif(sum(produksi), 0), 1) AS pct_kelebihan,
       round(sum(produksi - penjualan_pelanggan)::numeric / count(DISTINCT tanggal), 1) AS kelebihan_unit_per_hari
  FROM mart.v_produksi_vs_penjualan WHERE tanggal NOT IN (SELECT tanggal FROM tutup)
 GROUP BY 1, 2 HAVING sum(produksi) > 1000 ORDER BY pct_kelebihan DESC LIMIT 5;

\echo '=== 4a. CUACA: penjualan per kondisi dan korelasi hujan'
WITH d AS (SELECT tanggal, max(kondisi_cuaca) AS kondisi, max(precip) AS hujan,
                  sum(total_penjualan_pelanggan) AS jual, sum(total_masuk) AS prod
             FROM mart.v_stok_vs_cuaca_kalender GROUP BY 1)
SELECT kondisi, count(*) AS hari, round(avg(jual), 0) AS rata_penjualan,
       round(100.0 * (avg(jual) / (SELECT avg(jual) FROM d WHERE kondisi = 'Tidak hujan' AND prod > 0) - 1), 1) AS pct_vs_tidak_hujan
  FROM d WHERE prod > 0 OR jual > 0 GROUP BY 1 ORDER BY rata_penjualan DESC;
WITH d AS (SELECT tanggal, max(precip) AS hujan, sum(total_penjualan_pelanggan) AS jual, sum(total_masuk) AS prod
             FROM mart.v_stok_vs_cuaca_kalender GROUP BY 1)
SELECT round(corr(hujan, jual)::numeric, 3) AS korelasi_hujan_penjualan,
       round(100.0 * (avg(jual) FILTER (WHERE hujan > 20) / avg(jual) FILTER (WHERE hujan = 0) - 1), 1) AS pct_hujan_lebat_vs_kering,
       count(*) FILTER (WHERE hujan > 20) AS hari_hujan_lebat
  FROM d WHERE prod > 0 OR jual > 0;

\echo '=== 4b. KALENDER: rata-rata penjualan per hari dibanding hari biasa'
WITH d AS (SELECT tanggal, bool_or(is_weekend) AS akhir_pekan, bool_or(is_libur_nasional) AS libur,
                  bool_or(is_cuti_bersama) AS cuti, bool_or(is_ramadhan) AS ramadan, bool_or(is_libur_sekolah) AS sekolah,
                  sum(total_penjualan_pelanggan) AS jual, sum(total_masuk) AS prod
             FROM mart.v_stok_vs_cuaca_kalender GROUP BY 1),
     b AS (SELECT avg(jual) AS acuan FROM d WHERE NOT (akhir_pekan OR libur OR cuti OR ramadan OR coalesce(sekolah, false))
                                              AND (prod > 0 OR jual > 0))
SELECT jenis, hari, rata, round(100.0 * (rata / acuan - 1), 1) AS pct_vs_hari_biasa FROM (
  SELECT 'hari biasa' AS jenis, count(*) AS hari, round(avg(jual), 0) AS rata FROM d
   WHERE NOT (akhir_pekan OR libur OR cuti OR ramadan OR coalesce(sekolah, false)) AND (prod > 0 OR jual > 0)
  UNION ALL SELECT 'akhir pekan', count(*), round(avg(jual), 0) FROM d WHERE akhir_pekan AND (prod > 0 OR jual > 0)
  UNION ALL SELECT 'libur nasional', count(*), round(avg(jual), 0) FROM d WHERE libur AND (prod > 0 OR jual > 0)
  UNION ALL SELECT 'Ramadan', count(*), round(avg(jual), 0) FROM d WHERE ramadan AND (prod > 0 OR jual > 0)
  UNION ALL SELECT 'libur sekolah', count(*), round(avg(jual), 0) FROM d WHERE sekolah AND (prod > 0 OR jual > 0)
) x CROSS JOIN b;

\echo '=== 4c. RAMADAN PER KATEGORI (rata-rata per hari, Ramadan vs bukan Ramadan, hari buka)'
WITH tutup AS (SELECT tanggal FROM mart.v_produksi_vs_penjualan GROUP BY 1
                HAVING sum(produksi) = 0 AND sum(penjualan_pelanggan) = 0),
     k AS (SELECT DISTINCT tanggal, is_ramadhan FROM mart.v_stok_vs_cuaca_kalender),
     d AS (SELECT p.kategori_produk, p.tanggal, k.is_ramadhan, sum(p.penjualan_pelanggan) AS jual
             FROM mart.v_produksi_vs_penjualan p JOIN k USING (tanggal)
            WHERE p.tanggal NOT IN (SELECT tanggal FROM tutup) GROUP BY 1, 2, 3)
SELECT kategori_produk, round(avg(jual) FILTER (WHERE is_ramadhan), 1) AS rata_ramadan,
       round(avg(jual) FILTER (WHERE NOT is_ramadhan), 1) AS rata_bukan_ramadan,
       round(100.0 * (avg(jual) FILTER (WHERE is_ramadhan) / avg(jual) FILTER (WHERE NOT is_ramadhan) - 1), 1) AS pct_perubahan
  FROM d GROUP BY 1 ORDER BY pct_perubahan DESC;

\echo '=== 5. MODEL PADA PERIODE UJI: produksi kebiasaan dibanding usulan model (prediksi + cadangan 10%)'
-- Perkiraan kasar per hari. Stok sisa hari sebelumnya tidak diperhitungkan, jadi angka
-- lebih dan kurang di sini bukan jumlah produk yang akan ditarik atau habis.
WITH m AS (SELECT nama_model || '_' || varian_fitur AS nama FROM mart.v_evaluasi_model WHERE dipilih),
     d AS (SELECT v.tanggal, v.sku, v.aktual, v.prediksi * 1.10 AS usulan, p.produksi, p.jumlah_ditarik
             FROM mart.v_prediksi_vs_aktual v JOIN m ON v.nama_model = m.nama
             JOIN mart.v_produksi_vs_penjualan p USING (tanggal, sku))
SELECT (SELECT nama FROM m) AS model, count(DISTINCT tanggal) AS hari_uji,
       sum(aktual) AS penjualan_aktual, sum(produksi) AS produksi_kebiasaan, round(sum(usulan)) AS produksi_usulan,
       round(100.0 * (sum(usulan) / sum(produksi) - 1), 1) AS pct_usulan_vs_kebiasaan,
       sum(jumlah_ditarik) AS ditarik_aktual,
       sum(greatest(produksi - aktual, 0)) AS lebih_harian_kebiasaan,
       round(sum(greatest(usulan - aktual, 0))) AS lebih_harian_usulan,
       sum(greatest(aktual - produksi, 0)) AS kurang_harian_kebiasaan,
       round(sum(greatest(aktual - usulan, 0))) AS kurang_harian_usulan
  FROM d;
