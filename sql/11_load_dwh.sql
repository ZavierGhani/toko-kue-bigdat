-- =====================================================================
-- 11: Muat DWH dari snapshot clean (staging.*_clean) yang sudah lolos quality gate
--   dimensi : upsert (tidak menghapus)
--   fakta   : tabel turunan, di-refresh penuh dalam SATU transaksi (hapus + isi);
--             jika pemeriksaan rekonsiliasi gagal, seluruh transaksi dibatalkan
--             dan isi fakta sebelumnya tetap utuh.
-- dim_produk dimuat oleh dokumentasi/10_load_dwh/load_dimensi_produk.sql.
-- Aman dijalankan berulang.
-- =====================================================================
BEGIN;

SELECT pg_advisory_xact_lock(1753202603);

DO $$
DECLARE active_batch integer;
BEGIN
  SELECT s.batch_id INTO active_batch
  FROM staging.clean_snapshot s
  JOIN staging.transform_run r ON r.batch_id = s.batch_id
  WHERE s.singleton AND r.status = 'SUKSES';
  IF active_batch IS NULL THEN RAISE EXCEPTION 'Tidak ada clean snapshot sukses'; END IF;
  IF EXISTS (SELECT 1 FROM staging.staging_stok_clean s
             LEFT JOIN dw.dim_produk p USING (sku) WHERE p.produk_key IS NULL) THEN
    RAISE EXCEPTION 'Ada SKU stok tanpa dim_produk; muat dimensi produk lebih dulu';
  END IF;
  IF EXISTS (SELECT 1 FROM staging.staging_cuaca_clean WHERE precip_hours IS NULL) THEN
    RAISE EXCEPTION 'Cuaca clean belum memakai skema Open-Meteo; jalankan pipeline';
  END IF;
END $$;

CREATE TEMP TABLE load_batch ON COMMIT DROP AS
WITH baru AS (
  INSERT INTO dw.log_etl (nama_proses, status, baris_dibaca)
  SELECT 'load_dwh_v1', 'BERJALAN',
         (SELECT count(*) FROM staging.staging_stok_clean)
  RETURNING batch_id)
SELECT batch_id FROM baru;

-- ---------- Dimensi waktu ----------
INSERT INTO dw.dim_bulan (bulan_key, tahun, bulan, nama_bulan, kuartal)
SELECT DISTINCT
  (extract(year FROM tanggal)*100 + extract(month FROM tanggal))::int,
  extract(year FROM tanggal)::smallint, extract(month FROM tanggal)::smallint,
  (ARRAY['Januari','Februari','Maret','April','Mei','Juni','Juli','Agustus',
         'September','Oktober','November','Desember'])[extract(month FROM tanggal)::int],
  extract(quarter FROM tanggal)::smallint
FROM staging.staging_kalender_clean
ON CONFLICT (bulan_key) DO NOTHING;

INSERT INTO dw.dim_minggu (minggu_key, tahun_iso, minggu_iso, tanggal_awal, tanggal_akhir)
SELECT DISTINCT
  to_char(tanggal, 'IYYYIW')::int,
  extract(isoyear FROM tanggal)::smallint, extract(week FROM tanggal)::smallint,
  date_trunc('week', tanggal)::date, (date_trunc('week', tanggal) + interval '6 day')::date
FROM staging.staging_kalender_clean
ON CONFLICT (minggu_key) DO NOTHING;

INSERT INTO dw.dim_libur (is_libur_nasional, nama_libur)
SELECT DISTINCT true, nama_libur
FROM staging.staging_kalender_clean
WHERE is_libur_nasional IS TRUE AND nama_libur IS NOT NULL
ON CONFLICT (nama_libur) DO NOTHING;

INSERT INTO dw.dim_tanggal (
  tanggal_key, tanggal, nama_hari, hari_dalam_minggu, hari_dalam_bulan, is_weekend,
  is_libur_sekolah, libur_key, ujian_key, minggu_key, bulan_key,
  is_cuti_bersama, nama_cuti_bersama, status_kalender_sekolah, is_ramadhan, dasar_libur_sekolah)
SELECT
  to_char(k.tanggal, 'YYYYMMDD')::int, k.tanggal, k.hari,
  extract(isodow FROM k.tanggal)::smallint, extract(day FROM k.tanggal)::smallint, k.is_weekend,
  k.is_libur_sekolah,                                   -- NULL tetap NULL (belum terverifikasi)
  COALESCE(l.libur_key, 0), 0,
  to_char(k.tanggal, 'IYYYIW')::int,
  (extract(year FROM k.tanggal)*100 + extract(month FROM k.tanggal))::int,
  k.is_cuti_bersama, k.nama_cuti_bersama, k.status_kalender_sekolah, k.is_ramadhan, k.dasar_libur_sekolah
FROM staging.staging_kalender_clean k
LEFT JOIN dw.dim_libur l ON l.nama_libur = k.nama_libur AND k.is_libur_nasional IS TRUE
ON CONFLICT (tanggal_key) DO UPDATE SET
  nama_hari = EXCLUDED.nama_hari, is_weekend = EXCLUDED.is_weekend,
  is_libur_sekolah = EXCLUDED.is_libur_sekolah, libur_key = EXCLUDED.libur_key,
  is_cuti_bersama = EXCLUDED.is_cuti_bersama, nama_cuti_bersama = EXCLUDED.nama_cuti_bersama,
  status_kalender_sekolah = EXCLUDED.status_kalender_sekolah, is_ramadhan = EXCLUDED.is_ramadhan,
  dasar_libur_sekolah = EXCLUDED.dasar_libur_sekolah;

-- ---------- Fakta (refresh penuh, urutan anak dulu) ----------
DELETE FROM dw.fact_agregatproduk;
DELETE FROM dw.fact_kejadianstok;
DELETE FROM dw.fact_stokharian;
DELETE FROM dw.fact_cuacaharian;

INSERT INTO dw.fact_cuacaharian
  (tanggal_key, kondisi_cuaca_key, tempmax, tempmin, humidity, precip, precip_hours, batch_id)
SELECT to_char(c.tanggal, 'YYYYMMDD')::int, COALESCE(kc.kondisi_cuaca_key, -1),
       c.tempmax, c.tempmin, c.humidity, c.precip, c.precip_hours, (SELECT batch_id FROM load_batch)
FROM staging.staging_cuaca_clean c
LEFT JOIN dw.dim_kondisicuaca kc ON kc.kondisi_cuaca = c.kondisi_cuaca;

INSERT INTO dw.fact_stokharian
  (tanggal_key, produk_key, stok_awal, masuk, terjual, jumlah_ditarik, penjualan_pelanggan,
   stok_akhir_sistem, selisih_produksi_jual, sell_through, flag_habis, id_record_sumber, batch_id)
SELECT to_char(s.tanggal, 'YYYYMMDD')::int, p.produk_key, s.stok_awal, s.masuk, s.terjual,
       s.jumlah_ditarik, s.penjualan_pelanggan, s.stok_akhir_sistem, s.selisih_produksi_jual,
       s.sell_through, s.flag_habis, s.id_record, (SELECT batch_id FROM load_batch)
FROM staging.staging_stok_clean s
JOIN dw.dim_produk p ON p.sku = s.sku;

INSERT INTO dw.fact_kejadianstok
  (tanggal_key, produk_key, jenis_kejadian_key, stok_awal, masuk, terjual, jumlah_ditarik,
   stok_akhir_sistem, batch_id)
SELECT f.tanggal_key, f.produk_key, j.jenis_kejadian_key, f.stok_awal, f.masuk, f.terjual,
       f.jumlah_ditarik, f.stok_akhir_sistem, (SELECT batch_id FROM load_batch)
FROM dw.fact_stokharian f
JOIN dw.dim_jeniskejadian j
  ON (j.kode_kejadian = 'HABIS' AND f.flag_habis)
  OR (j.kode_kejadian = 'DITARIK' AND f.jumlah_ditarik > 0);

INSERT INTO dw.fact_agregatproduk
  (minggu_key, produk_key, hari_tercatat, stok_awal_minggu, total_masuk, total_terjual,
   total_ditarik, total_penjualan_pelanggan, rata_terjual_per_hari, jumlah_hari_ditarik,
   jumlah_hari_habis, sell_through_mingguan, batch_id)
SELECT t.minggu_key, f.produk_key, count(*)::smallint,
       (array_agg(f.stok_awal ORDER BY t.tanggal))[1],
       sum(f.masuk), sum(f.terjual), sum(f.jumlah_ditarik), sum(f.penjualan_pelanggan),
       round(avg(f.penjualan_pelanggan)::numeric, 2),
       count(*) FILTER (WHERE f.jumlah_ditarik > 0)::smallint,
       count(*) FILTER (WHERE f.flag_habis)::smallint,
       round(sum(f.penjualan_pelanggan)::numeric
             / NULLIF((array_agg(f.stok_awal ORDER BY t.tanggal))[1] + sum(f.masuk), 0), 4),
       (SELECT batch_id FROM load_batch)
FROM dw.fact_stokharian f
JOIN dw.dim_tanggal t ON t.tanggal_key = f.tanggal_key
GROUP BY t.minggu_key, f.produk_key;

-- ---------- Rekonsiliasi: gagal = rollback seluruh pemuatan ----------
DO $$
DECLARE a bigint; b bigint;
BEGIN
  SELECT count(*) INTO a FROM staging.staging_stok_clean;
  SELECT count(*) INTO b FROM dw.fact_stokharian;
  IF a <> b THEN RAISE EXCEPTION 'Jumlah baris stok tidak cocok: clean=% fakta=%', a, b; END IF;
  SELECT sum(penjualan_pelanggan) INTO a FROM staging.staging_stok_clean;
  SELECT sum(penjualan_pelanggan) INTO b FROM dw.fact_stokharian;
  IF a <> b THEN RAISE EXCEPTION 'Total penjualan_pelanggan tidak cocok'; END IF;
  SELECT sum(penjualan_pelanggan) INTO a FROM dw.fact_stokharian;
  SELECT sum(total_penjualan_pelanggan) INTO b FROM dw.fact_agregatproduk;
  IF a <> b THEN RAISE EXCEPTION 'Agregat mingguan tidak cocok dengan fakta harian'; END IF;
  SELECT count(*) INTO a FROM staging.staging_cuaca_clean;
  SELECT count(*) INTO b FROM dw.fact_cuacaharian;
  IF a <> b THEN RAISE EXCEPTION 'Jumlah baris cuaca tidak cocok'; END IF;
  SELECT count(*) INTO a FROM staging.staging_kalender_clean;
  SELECT count(*) INTO b FROM dw.dim_tanggal;
  IF a <> b THEN RAISE EXCEPTION 'dim_tanggal tidak cocok dengan kalender clean'; END IF;
  SELECT count(*) INTO a FROM staging.staging_stok_clean WHERE flag_habis;
  SELECT count(*) INTO b FROM dw.fact_kejadianstok k JOIN dw.dim_jeniskejadian j USING (jenis_kejadian_key)
   WHERE j.kode_kejadian = 'HABIS';
  IF a <> b THEN RAISE EXCEPTION 'Kejadian HABIS tidak cocok'; END IF;
  SELECT count(*) INTO a FROM staging.staging_stok_clean WHERE jumlah_ditarik > 0;
  SELECT count(*) INTO b FROM dw.fact_kejadianstok k JOIN dw.dim_jeniskejadian j USING (jenis_kejadian_key)
   WHERE j.kode_kejadian = 'DITARIK';
  IF a <> b THEN RAISE EXCEPTION 'Kejadian DITARIK tidak cocok'; END IF;
END $$;

UPDATE dw.log_etl
SET status = 'SUKSES', waktu_selesai = clock_timestamp(),
    baris_dimuat = (SELECT count(*) FROM dw.fact_stokharian), baris_ditandai = 0
WHERE batch_id = (SELECT batch_id FROM load_batch);

COMMIT;
