-- Menutup baris log yang berstatus BERJALAN tetapi prosesnya sudah tidak ada.
-- Baris seperti ini tertinggal ketika proses dihentikan paksa, misalnya saat container kehabisan
-- memori, sehingga tidak sempat menulis status akhirnya. Aman dijalankan berulang.
UPDATE dw.log_etl
   SET status = 'GAGAL', waktu_selesai = clock_timestamp(), pesan_error = 'PROSES_TERPUTUS'
 WHERE status = 'BERJALAN' AND waktu_mulai < now() - interval '6 hours';

UPDATE staging.transform_run
   SET status = 'GAGAL', waktu_selesai = clock_timestamp(),
       summary = CAST('{"error_code":"PROSES_TERPUTUS"}' AS jsonb)
 WHERE status = 'BERJALAN' AND waktu_mulai < now() - interval '6 hours';

SELECT batch_id, nama_proses, status, pesan_error, waktu_mulai, waktu_selesai
  FROM dw.log_etl WHERE pesan_error = 'PROSES_TERPUTUS' ORDER BY batch_id DESC LIMIT 10;
