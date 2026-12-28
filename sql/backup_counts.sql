SELECT 'dw.fact_stokharian', count(*) FROM dw.fact_stokharian
UNION ALL SELECT 'dw.fact_cuacaharian', count(*) FROM dw.fact_cuacaharian
UNION ALL SELECT 'dw.fact_kejadianstok', count(*) FROM dw.fact_kejadianstok
UNION ALL SELECT 'dw.fact_agregatproduk', count(*) FROM dw.fact_agregatproduk
UNION ALL SELECT 'dw.dim_tanggal', count(*) FROM dw.dim_tanggal
UNION ALL SELECT 'dw.dim_produk', count(*) FROM dw.dim_produk
UNION ALL SELECT 'staging.staging_stok_clean', count(*) FROM staging.staging_stok_clean
UNION ALL SELECT 'staging.ingestion_file', count(*) FROM staging.ingestion_file
UNION ALL SELECT 'mart.v_ml_dataset', count(*) FROM mart.v_ml_dataset
ORDER BY 1;
