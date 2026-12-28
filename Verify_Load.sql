\pset pager off
SELECT 'fact_stokharian' AS tabel, count(*) AS baris FROM dw.fact_stokharian
UNION ALL SELECT 'fact_cuacaharian', count(*) FROM dw.fact_cuacaharian
UNION ALL SELECT 'fact_kejadianstok', count(*) FROM dw.fact_kejadianstok
UNION ALL SELECT 'fact_agregatproduk', count(*) FROM dw.fact_agregatproduk
UNION ALL SELECT 'dim_tanggal', count(*) FROM dw.dim_tanggal
UNION ALL SELECT 'dim_minggu', count(*) FROM dw.dim_minggu
UNION ALL SELECT 'dim_bulan', count(*) FROM dw.dim_bulan
UNION ALL SELECT 'dim_libur', count(*) FROM dw.dim_libur
UNION ALL SELECT 'dim_produk', count(*) FROM dw.dim_produk;
SELECT j.kode_kejadian, count(*) AS baris
FROM dw.fact_kejadianstok k JOIN dw.dim_jeniskejadian j USING (jenis_kejadian_key) GROUP BY 1 ORDER BY 1;
SELECT min(t.tanggal) AS awal, max(t.tanggal) AS akhir, count(DISTINCT f.produk_key) AS produk,
       sum(f.terjual) AS terjual, sum(f.jumlah_ditarik) AS ditarik, sum(f.penjualan_pelanggan) AS penjualan_pelanggan
FROM dw.fact_stokharian f JOIN dw.dim_tanggal t USING (tanggal_key);
SELECT batch_id, nama_proses, status, baris_dibaca, baris_dimuat FROM dw.log_etl ORDER BY batch_id DESC LIMIT 3;
-- Data mart: setiap view harus bisa dibaca dan berisi baris
DO $$
DECLARE v record; n bigint;
BEGIN
  FOR v IN SELECT table_name FROM information_schema.views WHERE table_schema = 'mart' ORDER BY 1 LOOP
    EXECUTE format('SELECT count(*) FROM mart.%I', v.table_name) INTO n;
    RAISE NOTICE 'mart.% : % baris', v.table_name, n;
    -- v_kualitas_data dan v_riwayat_kualitas_data merangkum baris yang ditolak quality gate;
    -- kosong berarti tidak ada penolakan, jadi keduanya boleh kosong.
    IF n = 0 AND v.table_name NOT IN ('v_kualitas_data','v_riwayat_kualitas_data') THEN RAISE EXCEPTION 'View mart kosong: %', v.table_name; END IF;
  END LOOP;
END $$;
