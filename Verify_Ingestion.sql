SELECT sumber,status,jumlah_baris,nama_file,raw_bucket,raw_object
FROM staging.ingestion_file ORDER BY file_id;
SELECT 'stok' AS sumber,count(*) AS jumlah_baris FROM staging.staging_stok_raw WHERE ingestion_file_id IS NOT NULL
UNION ALL SELECT 'master_sku',count(*) FROM staging.staging_master_sku_raw WHERE ingestion_file_id IS NOT NULL
UNION ALL SELECT 'cuaca',count(*) FROM staging.staging_cuaca_raw WHERE ingestion_file_id IS NOT NULL
UNION ALL SELECT 'kalender',count(*) FROM staging.staging_kalender_raw WHERE ingestion_file_id IS NOT NULL;
SELECT batch_id,nama_proses,status,baris_dibaca,baris_dimuat,baris_ditandai,pesan_error
FROM dw.log_etl ORDER BY batch_id DESC LIMIT 5;
SELECT tanggal,sku,terjual,jumlah_ditarik,stok_akhir_manual,ada_centang
FROM staging.staging_stok_raw WHERE ingestion_file_id IS NOT NULL
AND jumlah_ditarik::integer>0 LIMIT 5;
SELECT tanggal,is_masa_ujian,is_libur_sekolah,status_kalender_sekolah
FROM staging.staging_kalender_raw WHERE ingestion_file_id IS NOT NULL LIMIT 3;
