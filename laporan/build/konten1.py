IMG = '/tmp/lap/img/'

def depan(L):
    L.daftar_field('Daftar Isi', 'TOC \\o "1-3" \\h \\z \\u',
                   'Daftar isi akan muncul setelah dokumen dibuka di Word dan field diperbarui (pilih Yes saat diminta, atau klik kanan lalu Update Field).')
    L.daftar_field('Daftar Gambar', 'TOC \\h \\z \\t "LapKetGambar,1"', 'Daftar gambar akan muncul setelah field diperbarui.')
    L.daftar_field('Daftar Tabel', 'TOC \\h \\z \\t "LapKetTabel,1"', 'Daftar tabel akan muncul setelah field diperbarui.')


def bab1(L):
    L.bab('Pendahuluan')
    L.h2('Latar Belakang')
    L.p('Pada usaha makanan yang produknya cepat basi, keputusan jumlah produksi harian menentukan dua jenis kerugian sekaligus. Produksi yang berlebih membuat produk melewati batas layak jual dan harus ditarik, sehingga bahan, tenaga, dan waktu terbuang. Produksi yang kurang membuat produk habis sebelum permintaan terpenuhi, sehingga peluang penjualan hilang. Laporan *Food Waste Index* mencatat bahwa limbah makanan di tingkat ritel dan rumah tangga masih menjadi masalah global yang besar (United Nations Environment Programme, 2024), dan penelitian tentang produk mudah rusak menunjukkan bahwa perencanaan produksi yang berbasis peramalan permintaan dapat menekan kedua risiko tersebut (Avishan et al., 2025; Motamedi et al., 2026).')
    L.p('Objek studi kasus laporan ini adalah sebuah toko kue di Banjarbaru, Kalimantan Selatan, dengan 110 produk dalam sembilan kategori, mulai dari cupcake, soft cookies, cake utuh, slice, dessert dan pastry, brownies, kue kering, minuman, hingga bahan baku. Data yang digunakan adalah data harian periode 1 Januari 2025 sampai 31 Oktober 2026, yaitu 73.590 catatan stok harian (110 produk dikali 669 hari). Selama periode itu, dari 778.906 unit yang diproduksi, sebanyak 123.846 unit atau 15,9% ditarik dari penjualan karena melewati batas simpan. Nilainya pada harga jual mencapai sekitar Rp3,69 miliar. Pada saat yang sama tercatat 4.067 kejadian produk habis, yang menandakan ada permintaan yang tidak terlayani.')
    L.p('Pada Ujian Tengah Semester, telah dirancang sebuah *data warehouse* (DWH) untuk mendukung evaluasi produksi dan pengelolaan stok toko ini. Laporan Ujian Akhir Semester ini melanjutkan rancangan tersebut menjadi sistem yang benar-benar berjalan dengan pendekatan *big data*. Data stok harian digabungkan dengan dua sumber eksternal, yaitu cuaca harian dari Open-Meteo dan kalender hari libur dari Nager.Date ditambah kalender resmi pemerintah, karena cuaca dan hari libur diketahui memengaruhi penjualan ritel (Badorf & Hoberg, 2020; Obermair et al., 2023). Seluruh data dialirkan melalui *pipeline* otomatis yang terdiri atas *ingestion*, *data lake*, ETL dengan *quality gate*, DWH dan *data mart*, model *machine learning*, hingga *dashboard* yang menghasilkan *insight* dan rekomendasi produksi.')
    L.h2('Urgensi')
    L.p('Tanpa sistem yang menyatukan data, keputusan produksi di toko ini dibuat berdasarkan kebiasaan. Hasil analisis pada laporan ini menunjukkan bahwa kebiasaan tersebut menghasilkan pola yang berulang: produksi hari kerja tidak diturunkan sesuai permintaan yang lebih rendah, sehingga 18 sampai 21% produksi hari Senin sampai Kamis tidak terjual pada hari yang sama, sedangkan pada akhir pekan hanya 10,5 sampai 13%. Di sisi lain, ada 14 produk yang habis pada minimal 15% hari buka. Kedua masalah ini tidak dapat dilihat dari laporan kasir yang hanya berupa daftar angka.')
    L.p('Urgensi kedua adalah keandalan data. Data eksternal berasal dari layanan pihak ketiga yang bisa gagal diakses, dan data internal bisa memuat baris yang rusak. Sistem yang tidak memiliki pemeriksaan kualitas akan menghasilkan angka yang keliru tanpa disadari, padahal angka itu dipakai untuk memutuskan jumlah produksi setiap hari. Karena itu sistem harus memiliki *quality gate*, mekanisme *retry*, jalur cadangan ketika API gagal, pencatatan proses, serta prosedur pemulihan bencana.')
    L.h2('Rumusan Masalah')
    L.poin(['Bagaimana membangun *pipeline big data* end-to-end yang otomatis dan andal untuk menyatukan data stok harian dengan data cuaca dan kalender, lengkap dengan *quality gate*, *retry*, *fallback*, pencatatan proses, dan pemulihan bencana?',
            'Seberapa akurat model *machine learning* dibandingkan metode sederhana dalam memprediksi penjualan harian per produk, diukur dengan WAPE, MAE, RMSE, dan R²?',
            'Sejauh mana arsitektur yang dibangun mampu menampung pertumbuhan volume data, dan bagian mana yang pertama kali menjadi batas?',
            '*Insight* dan rekomendasi produksi apa yang dapat ditarik dari DWH dan model untuk mengurangi produk ditarik tanpa menambah kejadian produk habis?'], bernomor=True)
    L.h2('Tujuan')
    L.poin(['Membangun *pipeline* otomatis dari sumber data sampai *dashboard* yang dijadwalkan dengan Apache Airflow dan dapat dijalankan ulang tanpa merusak data.',
            'Membangun DWH berskema *galaxy* beserta *data mart* yang menjadi sumber tunggal bagi analisis, model, dan *dashboard*.',
            'Melatih dan mengevaluasi model XGBoost terhadap *baseline* secara jujur, termasuk uji signifikansi, *backtest*, dan uji musiman.',
            'Mengukur kemampuan arsitektur terhadap pertumbuhan data melalui uji skala.',
            'Menyajikan *dashboard* interaktif dan merumuskan tiga sampai lima *insight* beserta rekomendasi produksi.'], bernomor=True)
    L.h2('Manfaat')
    L.poin(['**Bagi pemilik toko:** usulan jumlah produksi harian per produk, daftar produk yang perlu dikurangi atau ditambah, dan cara memantau dampaknya melalui *dashboard*.',
            '**Bagi pengembangan sistem:** arsitektur yang dapat dijalankan ulang dari repositori, terdokumentasi, dan batas kapasitasnya sudah diukur.',
            '**Bagi penulis:** penerapan konsep *big data*, rekayasa data, dan *machine learning* pada persoalan produksi dan stok toko kue.'])
    L.h2('Batasan Masalah')
    L.poin(['Data berasal dari satu toko dengan periode 1 Januari 2025 sampai 31 Oktober 2026. Hasil analisis tidak otomatis berlaku untuk toko lain.',
            'Kolom produk masuk diperlakukan sebagai produksi, sesuai keterangan pemilik usaha. Biaya bahan dan kapasitas dapur tidak tersedia, sehingga nilai produk ditarik dihitung pada harga jual, bukan biaya produksi.',
            'Pemrosesan dilakukan secara *batch* harian, bukan *streaming*, karena keputusan produksi dibuat sekali sehari.',
            'Model memakai cuaca yang tercatat pada hari target. Dalam pemakaian nyata yang tersedia adalah ramalan cuaca, sehingga akurasi di lapangan dapat sedikit lebih rendah.',
            'Data libur sekolah hanya terverifikasi sebagian (56 hari positif). Hari yang belum terverifikasi dibiarkan kosong dan tidak dianggap bukan libur.'])


def bab2(L):
    L.bab('Desain dan Rancangan')
    L.h2('Analisis Kebutuhan')
    L.p('Kebutuhan sistem diturunkan dari satu pertanyaan bisnis yang dijawab setiap hari oleh pemilik toko: berapa unit setiap produk yang harus diproduksi besok. Dari pertanyaan tersebut disusun kebutuhan fungsional dan nonfungsional pada Tabel 2.1.')
    L.tabel(['Kebutuhan', 'Uraian', 'Komponen yang memenuhi'], [
        ['Integrasi data', 'Menyatukan stok harian, master produk, cuaca, dan kalender berdasarkan tanggal dan produk', 'Ingestion, ETL, DWH'],
        ['Penyimpanan historis', 'Menyimpan data mentah apa adanya dan data bersih yang siap dianalisis', 'Data lake MinIO, skema staging dan dw'],
        ['Kualitas data', 'Menolak data rusak sebelum masuk DWH dan mencatat alasannya', 'Aturan transform, quality gate, reject log'],
        ['Otomatisasi', 'Pembaruan harian tanpa campur tangan manual, dengan retry', 'Apache Airflow'],
        ['Keandalan', 'Tetap berjalan saat API gagal; data dapat dipulihkan', 'Fallback snapshot, backup dan restore'],
        ['Prediksi', 'Perkiraan penjualan harian per produk yang lebih baik dari cara sederhana', 'Pipeline ML, XGBoost'],
        ['Penyajian', 'KPI, grafik, filter, aktual dibanding prediksi, dan simulasi rencana produksi', 'Dashboard Streamlit'],
        ['Keamanan', 'Kredensial tidak tertulis di kode atau repositori', 'Berkas .env, .gitignore'],
    ], 'Kebutuhan sistem', lebar=[1.2, 3, 1.8])
    L.h2('Karakteristik Big Data (5V)')
    L.p('Konsep *big data* umumnya dijelaskan melalui karakteristik *volume*, *velocity*, dan *variety* (Laney, 2001), yang kemudian diperluas dengan *veracity* dan *value* (Gandomi & Haider, 2015). Penilaian proyek ini terhadap kelima karakteristik tersebut ditulis apa adanya pada Tabel 2.2. Klaim yang dibuat bukan bahwa datanya sudah besar, tetapi bahwa arsitekturnya siap tumbuh dan batasnya sudah diukur.')
    L.tabel(['V', 'Penilaian', 'Bukti'], [
        ['Volume', 'Lemah untuk ukuran sekarang, arsitektur siap tumbuh', '73.590 baris fakta, 5,1 MB CSV, 100 MB DWH. Uji skala membuktikan pipeline yang sama sanggup sampai 1,1 juta baris dengan waktu proses linear, dan batas pertamanya (memori transform, sekitar 1,59 juta baris pada 8 GB) sudah diketahui (subbab 4.2).'],
        ['Variety', 'Kuat', 'Empat sumber berbeda bentuk: CSV transaksi stok (12 kolom), CSV master produk, JSON Open-Meteo, JSON Nager.Date ditambah berkas kalender resmi. Respons API disimpan mentah di data lake lalu diseragamkan di staging.'],
        ['Velocity', 'Sedang', 'Pipeline berjalan otomatis setiap hari pukul 02:00 WITA. Cuaca ditarik bertahap: hanya tanggal yang belum ada, ditambah tujuh hari terakhir untuk koreksi. Pemrosesan batch harian sesuai ritme keputusan produksi.'],
        ['Veracity', 'Kuat', 'Aturan kualitas per baris dan lima pemeriksaan quality gate. Batch yang melanggar ditolak utuh. Setiap berkas punya sidik SHA-256 dan lineage sampai baris sumber. Libur sekolah yang belum terverifikasi dibiarkan kosong. Saat API gagal, snapshot terakhir yang lengkap dipakai dan dicatat.'],
        ['Value', 'Kuat', 'WAPE turun dari 36,0% (rata-rata 7 hari) menjadi 31,5%, bermakna secara statistik. Hasilnya dipakai langsung sebagai usulan produksi harian di dashboard untuk menekan 123.846 unit yang ditarik.'],
    ], 'Penilaian karakteristik 5V', lebar=[0.8, 1.5, 4.7])
    L.h2('Sumber Data')
    L.p('Sistem memakai empat sumber data. Dua sumber internal berasal dari sistem kasir toko dalam bentuk berkas CSV, sedangkan dua sumber eksternal diambil melalui API publik yang tidak memerlukan kunci akses. Ringkasannya ada pada Tabel 2.3.')
    L.tabel(['Sumber', 'Jenis', 'Isi', 'Grain dan ukuran'], [
        ['Data stok harian', 'Internal, CSV', 'Stok awal, masuk (produksi), terjual, jumlah ditarik, stok akhir sistem, satuan', 'Produk x hari; 73.590 baris'],
        ['Master produk', 'Internal, CSV', 'Nama, kategori, ukuran varian, daya tahan, harga jual, lokasi simpan, batas simpan', 'Produk; 110 baris'],
        ['Open-Meteo Historical Weather API', 'Eksternal, JSON', 'Suhu maksimum dan minimum, kelembapan, curah hujan, jam hujan', 'Hari; 669 baris'],
        ['Nager.Date API dan kalender resmi', 'Eksternal, JSON dan berkas', 'Libur nasional, cuti bersama, Ramadan, libur sekolah', 'Hari; 669 baris'],
    ], 'Sumber data', lebar=[1.6, 1.1, 2.8, 1.5])
    L.p('Beberapa aturan bisnis ditetapkan agar istilah dibaca seragam di seluruh laporan, mengikuti definisi pada laporan analisis visual sebelumnya. Penjualan pelanggan adalah jumlah terjual dikurangi jumlah ditarik, dan inilah target prediksi model. Persentase ditarik adalah jumlah ditarik dibagi produksi. Sell-through adalah penjualan pelanggan dibagi stok awal periode ditambah produksi. Produk disebut habis pada hari ketika stok akhir sistem bernilai nol, tidak ada penarikan, dan ada penjualan, dan disebut sering habis bila hal itu terjadi pada minimal 15% hari buka. Hari buka tidak mencakup 12 hari ketika toko tutup saat Idulfitri dan Iduladha.')
    L.h2('Rancangan Arsitektur dan Alur Data')
    L.p('Arsitektur sistem mengikuti alur yang diminta, yaitu *business problem*, sumber data, *ingestion*, *data lake*, ETL, DWH dan *data mart*, *machine learning*, *dashboard*, *insight*, dan rekomendasi. Gambar 2.1 memperlihatkan alur tersebut. Seluruh komponen berjalan sebagai *container* Docker dan diorkestrasi oleh Apache Airflow.')
    L.tempat_gambar('Diagram arsitektur dibuat di draw.io (app.diagrams.net). Alur kiri ke kanan: Sumber data (CSV stok, master produk, Open-Meteo, Nager.Date + kalender resmi) -> Ingestion -> Data lake MinIO (raw, backup) -> Staging PostgreSQL (raw, clean, reject log) -> Quality gate -> DWH dw (5 fakta, 11 dimensi) -> Data mart -> Model ML (XGBoost) -> Dashboard Streamlit -> Insight dan rekomendasi. Airflow digambar sebagai kotak besar yang membungkus Ingestion sampai Model ML. Isi lengkap ada di laporan/panduan_gambar.md.', 'Arsitektur dan alur data end-to-end', tinggi_cm=9)
    L.p('Data mentah dari setiap sumber disimpan lebih dulu di *data lake* MinIO dengan nama objek berdasarkan sidik SHA-256 isinya, sehingga berkas yang sama selalu berada di lokasi yang sama dan tidak pernah ditimpa. Salinan mentahnya juga dimuat ke skema *staging* dalam bentuk teks apa adanya. Tahap *transform* kemudian mengonversi tipe, memeriksa aturan kualitas per baris, dan menerbitkan satu *snapshot* data bersih secara atomik. *Quality gate* memeriksa *snapshot* itu sebelum pemuatan ke DWH. Data yang lolos dimuat ke skema `dw`, lalu disajikan melalui *view* di skema `mart` yang dibaca oleh model dan *dashboard*. Model menulis kembali hasil prediksinya ke DWH, sehingga *dashboard* dapat membandingkan aktual dan prediksi.')
    L.h2('Desain Data Warehouse')
    L.p('DWH dirancang dengan pendekatan dimensional Kimball (Kimball & Ross, 2013) dalam bentuk skema *galaxy* atau *fact constellation*, yaitu beberapa tabel fakta yang berbagi dimensi yang sama. Pilihan ini mempertahankan rancangan UTS dan menambahkan satu tabel fakta prediksi. Gambar 2.2 memperlihatkan hubungan antartabel, dan Tabel 2.4 merangkum tabel fakta beserta grain-nya.')
    L.tempat_gambar('Skema galaxy dibuat di dbdiagram.io: tempel isi berkas laporan/skema_dwh.dbml, rapikan posisi tabel (fakta di tengah, dimensi di sekeliling), lalu Export > PNG.', 'Skema galaxy data warehouse', tinggi_cm=10)
    L.tabel(['Tabel fakta', 'Grain', 'Ukuran utama', 'Dimensi'], [
        ['fact_stokharian', 'Tanggal x produk', 'stok awal, masuk, terjual, ditarik, penjualan pelanggan, stok akhir, sell-through, tanda habis', 'tanggal, produk'],
        ['fact_cuacaharian', 'Tanggal', 'suhu, kelembapan, curah hujan, jam hujan', 'tanggal, kondisi cuaca'],
        ['fact_kejadianstok', 'Tanggal x produk x jenis kejadian', 'kejadian habis dan ditarik beserta angka stoknya', 'tanggal, produk, jenis kejadian'],
        ['fact_agregatproduk', 'Minggu x produk', 'total mingguan, hari ditarik, hari habis, sell-through mingguan', 'minggu, produk'],
        ['fact_prediksi_penjualan', 'Tanggal x produk x model', 'aktual dan prediksi setiap model pada periode uji', 'tanggal, produk'],
    ], 'Tabel fakta data warehouse', lebar=[1.6, 1.4, 2.6, 1.4])
    L.p('Dimensi yang dipakai berjumlah sebelas: `dim_tanggal`, `dim_produk`, `dim_kategori`, `dim_lokasisimpan`, `dim_jeniskue`, `dim_libur`, `dim_ujian`, `dim_minggu`, `dim_bulan`, `dim_kondisicuaca`, dan `dim_jeniskejadian`. Setiap dimensi memiliki baris *unknown member* agar fakta yang atributnya belum diketahui tetap dapat dimuat tanpa melanggar kunci asing. Selain itu terdapat tabel `hasil_evaluasi_model` untuk metrik setiap model dan tabel `log_etl` untuk jejak setiap proses.')
    L.h2('Lingkungan Pengembangan')
    L.p('Seluruh sistem berjalan di satu komputer dengan Docker Desktop yang diberi memori 8 GB. Perangkat lunak dan versinya dikunci agar hasilnya dapat diulang, seperti pada Tabel 2.5.')
    L.tabel(['Komponen', 'Teknologi dan versi', 'Peran'], [
        ['Infrastruktur', 'Docker Compose', 'Menjalankan seluruh layanan sebagai container'],
        ['Data lake', 'MinIO', 'Penyimpanan objek untuk data mentah dan backup'],
        ['DWH', 'PostgreSQL 16', 'Skema staging, dw, dan mart'],
        ['Orkestrasi', 'Apache Airflow 2.9.3 (Python 3.12)', 'Penjadwalan, retry, dan pencatatan task'],
        ['Pengolahan', 'Python, pandas, SQLAlchemy', 'Ingestion, transform, dan pemuatan'],
        ['Machine learning', 'XGBoost 3.4.1, NumPy, SciPy', 'Pelatihan, evaluasi, dan prediksi'],
        ['Dashboard', 'Streamlit 1.40.2, Plotly', 'Visualisasi interaktif dan simulasi produksi'],
        ['Skrip pengoperasian', 'Windows PowerShell', 'Menjalankan pipeline, migrasi, backup, dan restore'],
    ], 'Lingkungan pengembangan', lebar=[1.3, 2, 3])
    L.tempat_gambar('Screenshot Docker Desktop atau hasil perintah `docker compose ps` yang menunjukkan container minio, dwh-db, airflow-db, airflow, dan dashboard berjalan.', 'Container sistem yang berjalan di Docker', tinggi_cm=6)
    L.h2('Tata Kelola Data')
    L.h3('Keamanan Data')
    L.p('Kredensial seperti nama pengguna dan kata sandi database, MinIO, dan Airflow tidak pernah ditulis di kode. Nilainya disimpan di berkas `.env` yang dibaca Docker Compose. Berkas ini beserta semua salinannya dikecualikan dari repositori melalui `.gitignore`, dan yang diunggah hanya `.env.example` berisi nama variabel tanpa nilai. Kedua API eksternal yang dipakai tidak memerlukan kunci akses, sehingga tidak ada kunci API yang perlu dilindungi. Layanan saling berkomunikasi melalui jaringan internal Docker, dan pesan kesalahan yang dicatat hanya memuat kode kesalahan, bukan alamat koneksi atau kredensial.')
    L.h3('Jaminan Kualitas Data')
    L.p('Kualitas dijaga dalam dua lapis. Lapis pertama adalah aturan per baris di tahap *transform*, yang memeriksa tipe dan rentang nilai, keunikan grain, keberadaan produk di master, kesinambungan tanggal per produk, kesamaan satuan, dan neraca stok. Pelanggaran tingkat ERROR membatalkan penerbitan *snapshot* baru, sehingga DWH tetap memakai data bersih sebelumnya. Lapis kedua adalah *quality gate* di Airflow yang berperan sebagai pemutus arus sebelum data menyentuh DWH. Rinciannya dibahas pada subbab 3.3.')
    L.h3('Audit, Lineage, dan Pemantauan')
    L.p('Setiap proses mencatat waktu mulai, waktu selesai, status, jumlah baris, dan kode kesalahan di tabel `dw.log_etl`. Setiap berkas sumber tercatat di `staging.ingestion_file` beserta sidik SHA-256, lokasi objek di *data lake*, dan jumlah barisnya. Setiap baris *staging* menyimpan nomor baris berkas asalnya, sehingga angka di DWH dapat ditelusuri balik sampai baris sumber. Riwayat penolakan disimpan di `staging.staging_reject_log` dan ditampilkan di tab Kualitas data pada *dashboard*.')
    L.h2('Penanganan Kegagalan dan Pemulihan')
    L.p('Strategi pemulihan dibangun di atas empat prinsip. Pertama, setiap tahap bersifat idempoten: pemuatan dilakukan dalam satu transaksi dengan pola hapus lalu isi ulang, sehingga *pipeline* dapat dijalankan ulang tanpa duplikasi. Kedua, data mentah selalu tersimpan di *data lake*, sehingga pemrosesan ulang selalu mungkin. Ketiga, bila API eksternal gagal, *pipeline* memakai *snapshot* terakhir yang lengkap dan mencatat kejadiannya, bukan berhenti atau mengisi tanggal kosong dengan tebakan. Keempat, DWH dicadangkan dengan `pg_dump`, diunggah ke bucket `backup` beserta *checksum*, dan pemulihannya diuji ke database terpisah. Hasil pengujian keempat prinsip ini dibahas pada subbab 4.1.')
    L.h2('Penjadwalan dan Otomatisasi')
    L.p('Seluruh tahap didefinisikan dalam satu DAG Airflow yang berjalan setiap hari pukul 02:00 WITA, tanpa *catchup*, dan hanya satu *run* aktif dalam satu waktu. Setiap task dicoba ulang satu kali setelah jeda lima menit bila gagal, dan setiap kejadian sukses, gagal, atau *retry* dicatat oleh *callback*. Urutan task diperlihatkan pada Gambar 2.4, lengkap dengan batas waktu eksekusi masing-masing.')
    L.tempat_gambar('Diagram urutan task dibuat di draw.io: delapan kotak berurutan sync_sumber_api (15 mnt) -> ingestion_raw (15) -> transform_clean (20) -> quality_gate (5) -> muat_dim_produk (5) -> muat_dwh (15) -> validasi_dwh (5) -> latih_model (45). Beri catatan: jadwal 02:00 WITA, retry 1 kali jeda 5 menit.', 'Urutan task DAG harian beserta batas waktunya', tinggi_cm=5)
    L.h2('Rancangan Machine Learning')
    L.p('Target prediksi adalah penjualan pelanggan per produk per hari. Data dibagi secara kronologis dengan rasio 80:20 pada tanggal 19 Juni 2026, sehingga data latih berisi 58.850 baris dan data uji 14.740 baris. Pembagian kronologis dipilih karena data acak akan membocorkan informasi masa depan ke data latih (Tashman, 2000). Semua fitur riwayat digeser minimal satu hari agar model hanya memakai informasi yang benar-benar tersedia pada saat prediksi dibuat.')
    L.p('Dua *baseline* dipakai sebagai pembanding, yaitu rata-rata bergerak tujuh hari (MA7) yang mewakili cara orang menebak tanpa model, dan *seasonal naive* tujuh hari yang menebak penjualan hari ini sama dengan hari yang sama pada pekan sebelumnya. Model utama adalah XGBoost (Chen & Guestrin, 2016) yang dilatih dalam dua varian: tanpa fitur eksternal, dan dengan fitur cuaca serta kalender. Aturan pemilihan ditetapkan di muka, yaitu model dengan WAPE terendah pada periode uji.')
    L.p('Metrik utama adalah WAPE (*weighted absolute percentage error*), yaitu jumlah galat absolut dibagi jumlah penjualan aktual. MAPE tidak dipakai karena banyak baris produk per hari bernilai nol, sehingga MAPE tidak terdefinisi pada baris itu dan menjadi tidak stabil (Hyndman & Koehler, 2006). WAPE setara dengan rasio MAD/Mean yang dianjurkan untuk deret dengan banyak nilai kecil (Kolassa & Schütz, 2007). MAE, RMSE, dan R² dilaporkan sebagai pelengkap.')
    L.tabel(['Metrik', 'Rumus', 'Makna'], [
        ['WAPE', 'Σ|y - ŷ| / Σ y', 'Persen meleset terhadap total penjualan; makin kecil makin baik'],
        ['MAE', '(1/n) Σ|y - ŷ|', 'Rata-rata meleset dalam unit per produk per hari'],
        ['RMSE', '√((1/n) Σ(y - ŷ)²)', 'Seperti MAE tetapi menghukum galat besar lebih berat'],
        ['R²', '1 - Σ(y - ŷ)² / Σ(y - ȳ)²', 'Proporsi variasi penjualan yang dijelaskan model'],
    ], 'Metrik evaluasi model', lebar=[0.8, 2.2, 3.5], rata=['c', 'c', 'l'])
