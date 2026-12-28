-- =====================================================================
-- 01: Schema dan tabel STAGING (back room)
-- Raw  : semua kolom bertipe teks + metadata audit (sesuai desain UTS)
-- Clean: hasil Transform (tipe sudah benar)
-- =====================================================================
CREATE SCHEMA IF NOT EXISTS staging;
CREATE SCHEMA IF NOT EXISTS dw;
CREATE SCHEMA IF NOT EXISTS mart;

-- ---------- STAGING RAW ----------
CREATE TABLE IF NOT EXISTS staging.staging_stok_raw (
    id_record          text,
    tanggal            text,
    sku                text,
    nama_produk        text,
    stok_awal          text,
    masuk              text,
    terjual            text,
    jumlah_ditarik     text,     -- produk ditarik karena melewati batas simpan
    stok_akhir_sistem  text,
    satuan             text,
    batch_id           integer,
    nama_file          text,
    nomor_baris_file   integer,
    waktu_muat         timestamp DEFAULT now()
);

CREATE TABLE IF NOT EXISTS staging.staging_master_sku_raw (
    sku                text,
    nama_produk        text,
    kategori_produk    text,
    ukuran_varian      text,
    daya_tahan         text,
    harga_jual         text,
    lokasi_simpan      text,
    batas_simpan_hari  text,
    batch_id           integer,
    nama_file          text,
    nomor_baris_file   integer,
    waktu_muat         timestamp DEFAULT now()
);

-- Cuaca: seluruh kolom file disimpan (13 kolom tambahan tidak dimuat ke DWH)
CREATE TABLE IF NOT EXISTS staging.staging_cuaca_raw (
    name_lokasi        text,
    datetime           text,
    tempmax            text,
    tempmin            text,
    feelslikemax       text,
    feelslikemin       text,
    feelslike          text,
    dew                text,
    humidity           text,
    precip             text,
    precipprob         text,
    preciptype         text,
    precipcover        text,   -- skema lama (Visual Crossing); tidak dipakai lagi
    precip_hours       text,
    windgust           text,
    windspeed          text,
    winddir            text,
    cloudcover         text,
    visibility         text,
    uvindex            text,
    batch_id           integer,
    nama_file          text,
    nomor_baris_file   integer,
    waktu_muat         timestamp DEFAULT now()
);

CREATE TABLE IF NOT EXISTS staging.staging_kalender_raw (
    tanggal            text,
    hari               text,
    is_weekend         text,
    is_libur_nasional  text,
    nama_libur         text,
    is_masa_ujian      text,
    jenis_ujian        text,
    is_libur_sekolah   text,
    batch_id           integer,
    nama_file          text,
    nomor_baris_file   integer,
    waktu_muat         timestamp DEFAULT now()
);

-- ---------- STAGING CLEAN ----------
CREATE TABLE IF NOT EXISTS staging.staging_stok_clean (
    id_record               varchar(50),
    tanggal                 date        NOT NULL,
    sku                     varchar(50) NOT NULL,
    nama_produk             varchar(255),
    stok_awal               integer,
    masuk                   integer,
    terjual                 integer,          -- kolom Majoo: penjualan pelanggan + produk ditarik
    jumlah_ditarik          integer,          -- ditarik karena melewati batas simpan
    penjualan_pelanggan     integer,          -- TURUNAN: terjual - jumlah_ditarik
    stok_akhir_sistem       integer,
    satuan                  varchar(30),
    selisih_produksi_jual   integer,          -- TURUNAN: masuk - penjualan_pelanggan
    sell_through            numeric(7,4),
    flag_habis              boolean DEFAULT false,
    batch_id                integer
);

CREATE TABLE IF NOT EXISTS staging.staging_master_sku_clean (
    sku                varchar(50) PRIMARY KEY,
    nama_produk        varchar(255),
    kategori_produk    varchar(100),
    ukuran_varian      varchar(100),
    jenis_kue          varchar(20),
    harga_jual         numeric(12,2),
    lokasi_simpan      varchar(20),
    batas_simpan_hari  smallint,
    batch_id           integer
);

CREATE TABLE IF NOT EXISTS staging.staging_cuaca_clean (
    tanggal       date PRIMARY KEY,
    tempmax       numeric(5,2),
    tempmin       numeric(5,2),
    humidity      numeric(5,2),
    precip        numeric(7,2),
    precip_hours  numeric(5,2),
    kondisi_cuaca varchar(30),
    batch_id      integer
);

CREATE TABLE IF NOT EXISTS staging.staging_kalender_clean (
    tanggal            date PRIMARY KEY,
    hari               varchar(10),
    is_weekend         boolean,
    is_libur_nasional  boolean,
    nama_libur         varchar(150),
    is_masa_ujian      boolean,
    jenis_ujian        varchar(100),
    is_libur_sekolah   boolean,
    batch_id           integer
);

-- Baris bermasalah (tidak dihapus, hanya dicatat)
CREATE TABLE IF NOT EXISTS staging.staging_reject_log (
    reject_id         bigserial PRIMARY KEY,
    batch_id          integer,
    sumber            varchar(30),
    nama_file         text,
    nomor_baris_file  integer,
    kode_aturan       varchar(10),      -- contoh: TV-03, TC-04
    alasan            text,
    waktu_catat       timestamp DEFAULT now()
);
