-- Memeriksa integritas hasil ML di DWH sesudah muatan terbaru. Hanya membaca, tidak mengubah apa pun.
\pset pager off
WITH periksa AS (
  SELECT 'baris prediksi tanpa pasangan di mart' AS pemeriksaan,
         count(*) FILTER (WHERE v.penjualan_pelanggan IS NULL) AS temuan, 0 AS harapan
    FROM dw.fact_prediksi_penjualan f
    JOIN dw.dim_tanggal d ON d.tanggal_key = f.tanggal_key
    JOIN dw.dim_produk p ON p.produk_key = f.produk_key
    LEFT JOIN mart.v_ml_dataset v ON v.tanggal = d.tanggal AND v.sku = p.sku
  UNION ALL
  SELECT 'kolom aktual tidak sama dengan penjualan_pelanggan',
         count(*) FILTER (WHERE f.aktual <> v.penjualan_pelanggan), 0
    FROM dw.fact_prediksi_penjualan f
    JOIN dw.dim_tanggal d ON d.tanggal_key = f.tanggal_key
    JOIN dw.dim_produk p ON p.produk_key = f.produk_key
    JOIN mart.v_ml_dataset v ON v.tanggal = d.tanggal AND v.sku = p.sku
  UNION ALL
  SELECT 'prediksi bernilai negatif', count(*) FILTER (WHERE prediksi < 0), 0
    FROM dw.fact_prediksi_penjualan
  UNION ALL
  SELECT 'jumlah model bertanda dipilih', count(*) FILTER (WHERE dipilih), 1
    FROM dw.hasil_evaluasi_model
  UNION ALL
  SELECT 'model dipilih bukan ber-WAPE terkecil pada uji utama',
         count(*) FILTER (WHERE dipilih AND wape > (SELECT min(wape) FROM dw.hasil_evaluasi_model
                                                     WHERE nama_model NOT LIKE '%musiman%')), 0
    FROM dw.hasil_evaluasi_model
  UNION ALL
  SELECT 'SKU tanpa 669 hari penuh', count(*), 0
    FROM (SELECT p.sku FROM dw.fact_stokharian f JOIN dw.dim_produk p ON p.produk_key = f.produk_key
           GROUP BY p.sku HAVING count(DISTINCT f.tanggal_key) <> 669) x
  UNION ALL
  SELECT 'baris log masih BERJALAN', count(*) FILTER (WHERE status = 'BERJALAN'), 0
    FROM dw.log_etl
  UNION ALL
  SELECT 'pelanggaran aturan kualitas data', count(*), 0 FROM mart.v_kualitas_data
)
SELECT pemeriksaan, temuan, harapan,
       CASE WHEN temuan = harapan THEN 'LOLOS' ELSE 'PERIKSA' END AS hasil
  FROM periksa ORDER BY (temuan = harapan), pemeriksaan;

-- Hitung ulang metrik dari isi tabel prediksi lalu bandingkan dengan tabel evaluasi.
SELECT e.nama_model, e.varian_fitur,
       round(e.wape::numeric, 5) AS wape_tabel,
       round((sum(abs(f.aktual - f.prediksi)) / sum(f.aktual))::numeric, 5) AS wape_hitung_ulang,
       round(abs(e.wape::numeric - sum(abs(f.aktual - f.prediksi)) / sum(f.aktual)), 5) AS selisih
  FROM dw.hasil_evaluasi_model e
  JOIN dw.fact_prediksi_penjualan f
    ON f.nama_model = e.nama_model || CASE WHEN e.varian_fitur = 'baseline' THEN ''
                                           ELSE '_' || e.varian_fitur END
    OR f.nama_model = CASE WHEN e.nama_model LIKE 'xgboost_uji_musiman'
                           THEN 'xgboost_' || e.varian_fitur || '_uji_musiman' ELSE NULL END
 GROUP BY e.nama_model, e.varian_fitur, e.wape
 ORDER BY e.wape;
