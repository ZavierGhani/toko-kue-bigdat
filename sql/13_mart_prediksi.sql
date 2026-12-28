-- View mart untuk dashboard: aktual vs prediksi per SKU per hari, untuk semua model.
CREATE OR REPLACE VIEW mart.v_prediksi_vs_aktual AS
SELECT d.tanggal,
       p.sku,
       p.nama_produk,
       k.kategori_produk,
       f.nama_model,
       f.aktual,
       f.prediksi,
       f.prediksi - f.aktual AS selisih,
       abs(f.prediksi - f.aktual) AS galat_absolut
FROM dw.fact_prediksi_penjualan f
JOIN dw.dim_tanggal d ON d.tanggal_key = f.tanggal_key
JOIN dw.dim_produk p ON p.produk_key = f.produk_key
JOIN dw.dim_kategori k ON k.kategori_key = p.kategori_key;

CREATE OR REPLACE VIEW mart.v_evaluasi_model AS
SELECT nama_model, varian_fitur, mae, rmse, r2, wape,
       jumlah_data_latih, jumlah_data_uji, dipilih, waktu_evaluasi
FROM dw.hasil_evaluasi_model;
