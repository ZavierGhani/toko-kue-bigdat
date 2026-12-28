-- =====================================================================
-- 04: Data referensi tetap dan unknown member
-- =====================================================================
-- Unknown member (-1) untuk SKU/atribut yang tidak dikenal
INSERT INTO dw.dim_lokasisimpan (lokasi_simpan_key, lokasi_simpan, batas_simpan_hari)
VALUES (-1, 'tidak dikenal', NULL) ON CONFLICT DO NOTHING;

INSERT INTO dw.dim_jeniskue (jenis_kue_key, jenis_kue, lokasi_simpan_key)
VALUES (-1, 'tidak dikenal', -1) ON CONFLICT DO NOTHING;

INSERT INTO dw.dim_kategori (kategori_key, kategori_produk)
VALUES (-1, 'Tidak dikenal') ON CONFLICT DO NOTHING;

INSERT INTO dw.dim_produk (produk_key, sku, nama_produk, kategori_key, jenis_kue_key)
VALUES (-1, 'UNKNOWN', 'Produk tidak dikenal', -1, -1) ON CONFLICT DO NOTHING;

-- Baris default untuk hari tanpa libur / ujian
INSERT INTO dw.dim_libur (libur_key, is_libur_nasional, nama_libur)
VALUES (0, false, 'Bukan libur') ON CONFLICT DO NOTHING;

INSERT INTO dw.dim_ujian (ujian_key, is_masa_ujian, jenis_ujian)
VALUES (0, false, 'Bukan masa ujian') ON CONFLICT DO NOTHING;

-- Jenis kejadian stok
INSERT INTO dw.dim_jeniskejadian (jenis_kejadian_key, kode_kejadian, keterangan, batas_bawah_permintaan) VALUES
 (1, 'HABIS',        'Stok akhir 0 dan terjual > 0. Penjualan hanya batas bawah permintaan.', true),
 (3, 'DITARIK',      'jumlah_ditarik > 0. Produk ditarik karena melewati batas simpan.',        false)
ON CONFLICT DO NOTHING;

-- Kondisi cuaca berdasarkan curah hujan harian (mm).
-- CATATAN: ambang batas ini asumsi awal, samakan dengan definisi di dokumen UTS bila berbeda.
INSERT INTO dw.dim_kondisicuaca (kondisi_cuaca_key, kondisi_cuaca, precip_min_mm, precip_max_mm) VALUES
 (-1, 'Tidak tersedia', NULL, NULL),
 (1,  'Tidak hujan',    0,     0.01),
 (2,  'Gerimis',        0.01,  5),
 (3,  'Hujan ringan',   5,     20),
 (4,  'Hujan sedang',   20,    50),
 (5,  'Hujan lebat',    50,    10000)
ON CONFLICT DO NOTHING;
