-- v_kualitas_data sebelumnya menjumlahkan seluruh isi staging.staging_reject_log tanpa menyaring
-- batch, sehingga penolakan dari transform yang gagal tetap terhitung walaupun data itu tidak pernah
-- dimuat ke DWH. Akibatnya dashboard melaporkan pelanggaran pada data yang sebenarnya bersih.
-- View sekarang disaring ke batch snapshot clean yang sedang aktif, yaitu data yang benar-benar ada
-- di DWH. Riwayat lengkapnya dipindahkan ke view tersendiri agar jejak auditnya tidak hilang.

CREATE OR REPLACE VIEW mart.v_kualitas_data AS
SELECT r.kode_aturan, r.sumber, COUNT(*) AS jumlah_baris,
       MIN(r.waktu_catat) AS pertama_dicatat, MAX(r.waktu_catat) AS terakhir_dicatat
  FROM staging.staging_reject_log r
 WHERE r.batch_id = (SELECT batch_id FROM staging.clean_snapshot WHERE singleton)
 GROUP BY r.kode_aturan, r.sumber;

CREATE OR REPLACE VIEW mart.v_riwayat_kualitas_data AS
SELECT r.batch_id,
       tr.status AS status_transform,
       (r.batch_id = (SELECT batch_id FROM staging.clean_snapshot WHERE singleton)) AS batch_aktif,
       r.kode_aturan, r.sumber, COUNT(*) AS jumlah_baris,
       MIN(r.waktu_catat) AS pertama_dicatat, MAX(r.waktu_catat) AS terakhir_dicatat
  FROM staging.staging_reject_log r
  LEFT JOIN staging.transform_run tr ON tr.batch_id = r.batch_id
 GROUP BY r.batch_id, tr.status, r.kode_aturan, r.sumber;

SELECT 'batch aktif' AS keterangan, (SELECT batch_id FROM staging.clean_snapshot WHERE singleton) AS batch_id,
       (SELECT COUNT(*) FROM mart.v_kualitas_data) AS pelanggaran_data_aktif,
       (SELECT COUNT(*) FROM mart.v_riwayat_kualitas_data) AS baris_riwayat;
