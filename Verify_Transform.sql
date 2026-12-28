\pset pager off
SELECT batch_id,rule_version,status,summary->>'errors' AS errors,summary->>'warnings' AS warnings,
 summary->>'continuity_explained_by_manual' AS penyesuaian_manual_terjelaskan
FROM staging.transform_run ORDER BY batch_id DESC LIMIT 3;
SELECT s.batch_id,j.key AS sumber,j.value->>'file_id' AS file_id,j.value->>'sha256' AS sha256
FROM staging.clean_snapshot s CROSS JOIN LATERAL jsonb_each(s.input_snapshot) j;
SELECT 'stok' AS sumber,count(*) AS jumlah_baris FROM staging.staging_stok_clean
UNION ALL SELECT 'master_sku',count(*) FROM staging.staging_master_sku_clean
UNION ALL SELECT 'cuaca',count(*) FROM staging.staging_cuaca_clean
UNION ALL SELECT 'kalender',count(*) FROM staging.staging_kalender_clean;
DO $$
DECLARE active_batch integer; source text; tbl text; expected bigint; actual bigint; snapshot jsonb;
BEGIN
 SELECT batch_id,input_snapshot INTO active_batch,snapshot FROM staging.clean_snapshot WHERE singleton;
 IF active_batch IS NULL THEN RAISE EXCEPTION 'Tidak ada clean snapshot'; END IF;
 IF NOT EXISTS(SELECT 1 FROM staging.transform_run WHERE batch_id=active_batch AND status='SUKSES') THEN
  RAISE EXCEPTION 'Snapshot bukan transform sukses'; END IF;
 IF EXISTS(SELECT 1 FROM staging.transform_issue WHERE batch_id=active_batch AND severity='ERROR') THEN
  RAISE EXCEPTION 'Quality gate memiliki error'; END IF;
 FOREACH source IN ARRAY ARRAY['stok','master_sku','cuaca','kalender'] LOOP
  tbl='staging_'||source||'_clean'; expected=(snapshot->source->>'expected_rows')::bigint;
  EXECUTE format('SELECT count(*) FROM staging.%I WHERE batch_id=$1 AND ingestion_file_id=$2',tbl)
   INTO actual USING active_batch,(snapshot->source->>'file_id')::bigint;
  IF expected IS NULL OR actual<>expected THEN RAISE EXCEPTION 'Jumlah/lineage clean tidak cocok: %',source; END IF;
  EXECUTE format('SELECT count(*) FROM staging.%I',tbl) INTO actual;
  IF actual<>expected THEN RAISE EXCEPTION 'Clean memuat versi/batch tambahan: %',source; END IF;
 END LOOP;
 IF EXISTS(SELECT 1 FROM staging.staging_stok_clean GROUP BY tanggal,sku HAVING count(*)>1) THEN
  RAISE EXCEPTION 'Duplikat grain tanggal SKU'; END IF;
 IF EXISTS(SELECT 1 FROM staging.staging_stok_clean WHERE penjualan_pelanggan IS DISTINCT FROM terjual-jumlah_ditarik) THEN
  RAISE EXCEPTION 'Perhitungan penjualan bersih salah'; END IF;
END $$;
SELECT tanggal,sku,terjual,jumlah_ditarik,penjualan_pelanggan,sell_through,flag_habis
FROM staging.staging_stok_clean WHERE jumlah_ditarik>0 ORDER BY tanggal,sku LIMIT 5;
SELECT
    COUNT(*) AS total_hari,
    COUNT(*) FILTER (
        WHERE is_ramadhan IS TRUE
    ) AS hari_ramadhan,
    COUNT(*) FILTER (
        WHERE is_libur_sekolah IS TRUE
    ) AS hari_libur_sekolah,
    COUNT(*) FILTER (
        WHERE is_ramadhan IS TRUE
          AND is_libur_sekolah IS TRUE
    ) AS irisan_keduanya,
    COUNT(*) FILTER (
        WHERE is_libur_sekolah IS NULL
    ) AS sekolah_belum_terverifikasi
FROM staging.staging_kalender_clean;