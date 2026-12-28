IMG = '/tmp/lap/img/'

def bab3(L):
    L.bab('Implementasi Sistem')
    L.h2('Implementasi Data Lake')
    L.p('*Data lake* diimplementasikan dengan MinIO, penyimpanan objek yang kompatibel dengan S3. Data lake menyimpan data mentah dalam bentuk aslinya agar dapat diproses ulang kapan pun (Hai et al., 2023). Empat bucket dibuat otomatis saat sistem pertama kali dijalankan, dua di antaranya dipakai oleh pipeline saat ini, seperti pada Tabel 3.1.')
    L.tabel(['Bucket', 'Isi', 'Aturan'], [
        ['raw', 'Berkas CSV sumber dan respons JSON API apa adanya, termasuk arsip setiap penarikan API', 'Nama objek berisi sidik SHA-256 isinya, sehingga berkas yang sama selalu berada di lokasi yang sama dan tidak pernah ditimpa'],
        ['backup', 'Dump DWH beserta checksum dan catatan jumlah baris', 'Diisi oleh skrip backup dan dibaca oleh uji restore'],
        ['archive, rejected', 'Belum dipakai oleh pipeline', 'Dibuat sejak awal untuk pengembangan berikutnya, misalnya pemindahan data lama dan penyimpanan baris yang ditolak'],
    ], 'Bucket pada data lake', lebar=[1.2, 2.6, 3.2])
    L.tempat_gambar('Screenshot konsol MinIO (http://localhost:9001) yang menunjukkan daftar bucket, sebaiknya dengan isi bucket raw terbuka.', 'Konsol MinIO dengan bucket data lake')
    L.h2('Implementasi Ingestion')
    L.p('Tahap *ingestion* dimulai dengan sinkronisasi sumber eksternal. Sistem menghitung tanggal yang dibutuhkan dari data stok, lalu hanya meminta cuaca untuk tanggal yang belum ada ditambah tujuh hari terakhir untuk koreksi data terbaru. Kalender hari libur diambil dari Nager.Date dan dilengkapi kalender resmi untuk cuti bersama, Ramadan, dan libur sekolah. Respons API diarsipkan ke bucket `raw` sebelum diubah menjadi berkas sumber yang aktif.')
    L.p('Respons kedua API divalidasi sebelum disimpan. Pengunduhan dicoba ulang sampai tiga kali dengan jeda bertambah, tetapi kesalahan dari sisi klien (kode HTTP di bawah 500) langsung dihentikan karena mengulangnya tidak akan berhasil. Respons cuaca harus memakai zona waktu Asia/Makassar, mencakup tepat rentang tanggal yang diminta, dan setiap nilainya berada dalam rentang wajar (Gambar 3.2). Respons hari libur harus berupa daftar libur Indonesia pada tahun yang diminta, mengikuti skema API versi 3, dan tidak memuat entri ganda (Gambar 3.3). Bila satu syarat tidak terpenuhi, respons ditolak dengan kode kesalahan yang jelas dan tidak pernah masuk ke *data lake*.')
    L.tempat_gambar('Screenshot kode dari VS Code: buka src/fetch_external_raw.py, baris 32 sampai 66 (fungsi download dan validate_weather).', 'Kode pengunduhan dan validasi API cuaca Open-Meteo', tinggi_cm=6)
    L.tempat_gambar('Screenshot kode dari VS Code: buka src/fetch_external_raw.py, baris 68 sampai 84 (fungsi validate_holidays).', 'Kode validasi API hari libur Nager.Date', tinggi_cm=6)
    L.p('Bila salah satu API gagal, sistem memeriksa apakah *snapshot* aktif masih lengkap untuk seluruh tanggal stok. Bila lengkap, *pipeline* berlanjut dalam mode `CSV_FALLBACK` dan kejadiannya ditandai di `log_etl`. Bila tidak lengkap, *pipeline* berhenti dengan kode `API_FAILED_AND_CACHE_INCOMPLETE`, karena mengisi tanggal kosong dengan tebakan akan merusak kebenaran data.')
    L.p('Setelah itu setiap berkas sumber diunggah ke bucket `raw`, dicatat di `staging.ingestion_file`, lalu dimuat ke tabel *staging raw* dalam bentuk teks apa adanya. Penyimpanan sebagai teks memastikan tidak ada konversi tipe diam-diam pada tahap ini. Unggahan dan pemuatan dibungkus mekanisme *retry* tiga kali dengan jeda bertambah, dan berkas yang identik dengan muatan sebelumnya dilewati dengan status `SKIP_IDENTIK`.')
    L.h2('Implementasi ETL dan Quality Gate')
    L.h3('Transform dan Aturan Kualitas per Baris')
    L.p('Tahap *transform* membaca *staging raw* sesuai sidik berkas yang aktif, memeriksa bahwa jumlah baris dan sidiknya cocok, lalu menjalankan aturan kualitas pada setiap baris. Kelompok aturannya tercantum pada Tabel 3.2. Hasil *transform* diterbitkan sebagai satu *snapshot* bersih dalam satu transaksi. Bila ada satu saja pelanggaran tingkat ERROR, *snapshot* baru tidak diterbitkan dan DWH tetap memakai *snapshot* sebelumnya. Proses ini dikunci dengan *advisory lock* PostgreSQL agar dua *transform* tidak berjalan bersamaan.')
    L.tabel(['Kelompok', 'Kode aturan', 'Contoh pemeriksaan', 'Tingkat'], [
        ['Tipe dan format', 'INTEGER, DECIMAL, BOOLEAN, DATE, LENGTH, PRECISION', 'stok harus bilangan bulat; tanggal harus valid', 'ERROR'],
        ['Rentang nilai', 'RANGE, TEMPS, RATIO', 'suhu minimum tidak melebihi suhu maksimum; kelembapan 0 sampai 100', 'ERROR'],
        ['Grain dan referensi', 'DUPLICATE, DUPID, SKU_FK', 'satu baris per tanggal dan produk; produk ada di master', 'ERROR'],
        ['Kelengkapan', 'DAY_GAP, SKU_DAYS, COVERAGE, EMPTY', 'tanggal per produk berurutan tanpa celah', 'ERROR'],
        ['Konsistensi bisnis', 'UNIT, BALANCE, WITHDRAW, SHELF, STORAGE', 'satuan satu produk konsisten; jumlah ditarik tidak melebihi terjual', 'ERROR'],
        ['Peringatan', 'NAME, NEG_MANUAL, CONTINUITY, LABEL, WEEKDAY', 'nama produk berbeda dengan master; stok akhir manual negatif', 'WARNING'],
    ], 'Kelompok aturan kualitas pada tahap transform', lebar=[1.2, 2.1, 2.6, 1.1])
    L.h3('Quality Gate')
    L.p('Sebelum data dimuat ke DWH, task `quality_gate` menjalankan lima pemeriksaan pada *snapshot* bersih. Bila satu saja gagal, task berhenti dengan kode kesalahannya, task berikutnya tidak berjalan, dan DWH tidak tersentuh. Kelima pemeriksaan itu ada pada Tabel 3.3.')
    L.tabel(['Kode', 'Pemeriksaan'], [
        ['QG_BUSINESS_RULE', 'penjualan pelanggan = terjual - ditarik, dan tanda habis sesuai definisinya'],
        ['QG_STOCK_BALANCE', 'stok awal + masuk - terjual = stok akhir sistem, dan tidak ada stok akhir negatif'],
        ['QG_DUPLICATE_GRAIN', 'tidak ada baris ganda untuk pasangan tanggal dan produk'],
        ['QG_WEATHER_COVERAGE', 'setiap tanggal stok memiliki data cuaca'],
        ['QG_CALENDAR_COVERAGE', 'setiap tanggal stok memiliki data kalender'],
    ], 'Lima pemeriksaan quality gate', lebar=[2.2, 3.8])
    L.p('Mekanisme ini terbukti bekerja selama pengerjaan. Satu batch pernah memuat kolom stok akhir manual dengan format desimal (0.0) pada kolom yang seharusnya bilangan bulat. Transform mencatat 2.750 baris pelanggaran pada batch itu, terdiri atas 1.335 baris dengan kode `ERROR:INTEGER` dan sisanya pelanggaran turunan seperti `DAY_GAP` dan `SKU_DAYS`, sehingga batch itu berstatus GAGAL dan DWH tetap memakai data bersih sebelumnya. Setelah berkas sumber diperbaiki, batch berikutnya lolos dengan 0 kesalahan.')
    L.p('Gambar 3.4 memperlihatkan implementasi *quality gate* sebagai task Airflow. Setiap pemeriksaan berupa kueri yang menghitung baris yang melanggar. Bila satu kueri menghasilkan angka di atas nol, task gagal dengan kode pemeriksaannya, dan task pemuatan DWH sesudahnya tidak dijalankan.')
    L.tempat_gambar('Screenshot kode dari VS Code: buka src/etl_tasks.py, baris 114 sampai 142 (fungsi quality_gate).', 'Kode quality gate sebelum pemuatan DWH', tinggi_cm=6)
    L.tempat_gambar('Screenshot hasil `.\\Run_Pipeline.ps1` yang diakhiri PIPELINE_VERIFIED_OK, atau tab Kualitas data pada dashboard yang menunjukkan riwayat quality gate.', 'Hasil pipeline raw sampai clean beserta verifikasinya')
    L.h2('Implementasi Data Warehouse dan Data Mart')
    L.p('Pemuatan DWH dilakukan dalam dua task. Task `muat_dim_produk` memperbarui dimensi produk beserta kategori, lokasi simpan, dan jenis kue. Task `muat_dwh` menjalankan `11_load_dwh.sql` yang mengisi dimensi tanggal, tabel fakta, dan agregat dalam satu transaksi. Di akhir transaksi dilakukan rekonsiliasi: jumlah baris dan total ukuran di fakta harus sama dengan *snapshot* bersih. Bila berbeda, seluruh transaksi dibatalkan. Setelah itu task `validasi_dwh` memeriksa tidak ada kunci yatim dan semua *view* mart terbaca.')
    L.p('Gambar 3.6 memperlihatkan DDL tabel fakta utama. Grain-nya satu produk per hari, dengan kunci primer gabungan tanggal dan produk sehingga satu produk tidak dapat tercatat dua kali pada hari yang sama. Setiap baris menyimpan `batch_id` yang merujuk ke `log_etl`, sehingga asal setiap angka dapat ditelusuri ke proses yang memuatnya.')
    L.tempat_gambar('Screenshot kode dari VS Code: buka sql/02_dw.sql, baris 105 sampai 122 (CREATE TABLE dw.fact_stokharian).', 'Kode SQL pembuatan tabel fakta stok harian', tinggi_cm=6)
    L.p('Skema `mart` menyediakan *view* yang langsung dipakai *dashboard* dan model, sehingga logika bisnis hanya ditulis sekali di database. Daftar *view*-nya ada pada Tabel 3.4.')
    L.tabel(['View', 'Kegunaan'], [
        ['v_produksi_vs_penjualan', 'Data harian per produk untuk KPI, tren, dan filter dashboard'],
        ['v_tren_mingguan', 'Sell-through dan total mingguan per produk'],
        ['v_evaluasi_produksi_produk', 'Status produksi per produk: kelebihan, kurang, keduanya, atau cukup pas'],
        ['v_stok_vs_cuaca_kalender', 'Penjualan harian yang digabung dengan cuaca dan kalender'],
        ['v_risiko_kedaluwarsa', 'Produk yang stoknya diperkirakan melewati batas simpan'],
        ['v_produk_habis_ditarik', 'Daftar kejadian habis dan ditarik'],
        ['v_ml_dataset', 'Dataset model: target, atribut produk, cuaca, dan kalender'],
        ['v_prediksi_vs_aktual, v_evaluasi_model', 'Hasil prediksi dan metrik setiap model'],
        ['v_kualitas_data, v_riwayat_kualitas_data', 'Pelanggaran aturan pada batch aktif dan riwayat seluruh batch'],
    ], 'View pada data mart', lebar=[2.2, 4])
    L.p('Status produksi per produk mengikuti definisi laporan analisis visual sebelumnya. Produk berstatus **cenderung kelebihan** bila unit ditarik minimal 10% dari produksinya, **cenderung kurang** bila habis pada minimal 15% hari buka, dan **kelebihan dan sering habis** bila memenuhi keduanya, yang menandakan produksinya tidak stabil.')
    L.h2('Implementasi Orkestrasi')
    L.p('DAG Airflow menjalankan delapan task secara berurutan, dari `sync_sumber_api` sampai `latih_model`. Setiap task membungkus fungsinya dengan pencatat proses, sehingga setiap eksekusi meninggalkan satu baris di `log_etl`. Kesalahan diteruskan ke Airflow agar mekanisme *retry* berjalan, dan proses yang terhenti paksa lebih dari enam jam ditutup otomatis sebagai GAGAL dengan kode `PROSES_TERPUTUS`, sehingga tidak ada catatan yang menggantung.')
    L.p('Definisi DAG-nya ada pada Gambar 3.7. Jadwal, jumlah *retry*, jeda *retry*, dan *callback* diatur sekali di `default_args` sehingga berlaku untuk kedelapan task, sedangkan batas waktu eksekusi diatur per task sesuai beratnya.')
    L.tempat_gambar('Screenshot kode dari VS Code: buka dags/olilacakes_pipeline.py, baris 22 sampai 55; usahakan baris dag_id dan tags tidak ikut terlihat.', 'Kode definisi DAG Airflow', tinggi_cm=6)
    L.tempat_gambar('Screenshot Airflow (http://localhost:8080), tampilan Graph DAG utama dengan delapan task berwarna hijau (success) pada satu run.', 'Tampilan DAG pada Apache Airflow')
    L.h2('Implementasi Machine Learning')
    L.p('*Pipeline machine learning* membaca `mart.v_ml_dataset`, membentuk fitur, melatih model, mengevaluasi, lalu menulis prediksi dan metrik ke DWH dalam satu transaksi. Model dan grafiknya juga disimpan sebagai berkas agar dapat dipakai *dashboard*. Daftar fitur ada pada Tabel 3.5.')
    L.tabel(['Kelompok', 'Fitur', 'Varian'], [
        ['Riwayat penjualan', 'lag 1, 7, 14, 30 hari; rata-rata bergerak 7 dan 30 hari; simpangan baku 7 hari', 'keduanya'],
        ['Riwayat penarikan dan habis', 'ditarik kemarin, rata-rata ditarik 7 hari, rasio ditarik 28 hari, habis kemarin, rata-rata habis 7 hari', 'keduanya'],
        ['Atribut produk', 'SKU, kategori, lokasi simpan (kategorikal), batas simpan, harga jual', 'keduanya'],
        ['Kalender dasar', 'hari dalam minggu, hari dalam bulan, akhir pekan, bulan', 'keduanya'],
        ['Cuaca', 'suhu maksimum dan minimum, kelembapan, curah hujan, jam hujan', 'dengan eksternal'],
        ['Kalender khusus', 'libur nasional, cuti bersama, Ramadan, libur sekolah', 'dengan eksternal'],
    ], 'Fitur model', lebar=[1.6, 4, 1.2])
    L.p('Hiperparameter dipilih dengan *grid search* kecil pada 60 hari terakhir data latih, tanpa menyentuh data uji. Grid-nya mencakup fungsi objektif `reg:squarederror` dan `count:poisson`, kedalaman pohon 4 dan 6, serta *learning rate* 0,05 dan 0,1, dengan *early stopping* untuk menentukan jumlah pohon. Objektif Poisson cocok untuk data hitungan bernilai nol ke atas. Hasil terbaiknya adalah Poisson dengan kedalaman 4, *learning rate* 0,1, dan 107 pohon untuk varian dengan eksternal, serta kedalaman 6, *learning rate* 0,1, dan 102 pohon untuk varian tanpa eksternal. Model akhir dilatih ulang pada seluruh data latih dengan pengaturan tersebut.')
    L.p('Tiga pengujian tambahan dilakukan agar hasilnya dapat dipercaya. Uji signifikansi memakai *bootstrap* per tanggal sebanyak 2.000 kali (Efron & Tibshirani, 1993) untuk melihat apakah selisih WAPE antarmodel nyata atau kebetulan. *Backtest rolling-origin* menguji model pada tiga jendela 60 hari berurutan dengan hiperparameter tetap (Tashman, 2000). Uji musiman melatih model sampai 14 Februari 2026 lalu mengujinya pada 15 Februari sampai 10 April 2026, periode yang mencakup Ramadan dan Lebaran.')
    L.p('Gambar 3.9 memperlihatkan cara metrik dan pembagian data dihitung. Kedua *baseline* dibentuk dari riwayat penjualan yang sudah digeser sehingga tidak memakai informasi hari yang diprediksi. Pembagian data dilakukan menurut tanggal, bukan acak, sehingga seluruh data uji terjadi sesudah data latih. Prediksi negatif dipotong menjadi nol sebelum metrik dihitung, karena penjualan tidak mungkin negatif.')
    L.tempat_gambar('Screenshot kode dari VS Code: buka src/ml_pipeline.py, baris 94 sampai 116 (baseline, metrics, wape_total_per_day, split_by_date).', 'Kode baseline, metrik evaluasi, dan pembagian data menurut waktu', tinggi_cm=6)
    L.h2('Implementasi Dashboard')
    L.p('*Dashboard* dibangun dengan Streamlit dan Plotly dan dijalankan sebagai *container* tersendiri yang membaca DWH secara langsung. Bagian atasnya memuat empat kartu KPI, yaitu penjualan pelanggan, produk ditarik, kejadian stok habis, dan produksi masuk beserta sell-through. Filter di *sidebar* mencakup periode, kategori, lokasi simpan, dan produk, dan seluruh tab memakai himpunan produk yang sama sehingga tidak ada grafik yang diam-diam mengabaikan filter. Isinya terbagi ke enam tab pada Tabel 3.6.')
    L.tabel(['Tab', 'Isi', 'Keputusan yang didukung'], [
        ['Produksi', 'Tren harian produksi, penjualan, dan ditarik; penjualan per kategori; heatmap kelebihan produksi per kategori dan hari; tren sell-through mingguan', 'Hari dan kategori mana yang produksinya perlu dipangkas'],
        ['Penarikan', 'Produk penyumbang penarikan terbesar, nilai penarikan per kategori, status produksi per produk, produk berisiko kedaluwarsa', 'Produk mana yang dikurangi lebih dulu'],
        ['Cuaca dan kalender', 'Penjualan menurut kondisi cuaca, pengaruh hari khusus, kenaikan penjualan per hari libur, hubungan curah hujan dan penjualan', 'Kapan produksi dinaikkan atau diturunkan'],
        ['Prediksi', 'Perbandingan model, aktual dibanding prediksi per hari dan per produk, galat per kategori', 'Seberapa jauh model dapat dipercaya'],
        ['Simulasi', 'Perkiraan dan usulan produksi untuk satu produk atau seluruh produk pada satu tanggal, dengan isian cuaca dan kalender otomatis', 'Berapa yang diproduksi besok'],
        ['Kualitas data', 'Pelanggaran aturan, riwayat quality gate, riwayat proses ETL, cakupan data', 'Apakah angka di dashboard dapat dipercaya'],
    ], 'Tab pada dashboard', lebar=[1.1, 3.6, 2])
    L.p('Tab Simulasi memakai model yang sama dengan *pipeline* dan modul pembentuk fitur yang sama, sehingga hasilnya identik dengan jalur pelatihan. Untuk tanggal di dalam periode data, cuaca dan kalender terisi otomatis dari DWH dan hasilnya dibandingkan dengan penjualan sebenarnya. Untuk tanggal sesudah data terakhir, cuaca diambil dari arsip atau ramalan Open-Meteo dan tetap dapat diubah. Hasilnya berupa usulan produksi, yaitu perkiraan penjualan ditambah cadangan yang dapat diatur, serta daftar rencana seluruh produk yang dapat diunduh sebagai CSV.')
    L.h2('Implementasi Backup dan Restore')
    L.p('Skrip `Backup_DWH.ps1` membuat dump DWH dengan `pg_dump` format *custom*, memeriksa keutuhannya dengan `pg_restore --list`, mencatat jumlah baris tabel kunci, lalu mengunggah dump dan catatannya ke bucket `backup` beserta *checksum* SHA-256. Skrip `Restore_Test.ps1` mengambil backup terbaru dari MinIO, memverifikasi *checksum*, memulihkannya ke database terpisah, lalu membandingkan jumlah baris dengan catatan saat backup. Database produksi tidak disentuh selama uji ini.')
    L.tempat_gambar('Screenshot hasil `.\\Backup_DWH.ps1` (BACKUP_OK) dan `.\\Restore_Test.ps1` (RESTORE_VERIFIED_OK), boleh digabung dalam satu gambar.', 'Hasil backup dan uji restore DWH')
