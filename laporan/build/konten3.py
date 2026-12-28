IMG = '/tmp/lap/img/'

def bab4(L):
    L.bab('Hasil dan Pembahasan')
    L.h2('Hasil Pipeline dan Data Warehouse')
    L.h3('Data yang Termuat')
    L.p('Pipeline memuat seluruh data periode 1 Januari 2025 sampai 31 Oktober 2026 tanpa kesalahan. Batch transform yang aktif berstatus SUKSES dengan 0 pelanggaran tingkat ERROR, dan rekonsiliasi pemuatan menunjukkan jumlah baris serta total penjualan di tabel fakta sama persis dengan *snapshot* bersih. Ringkasan isi DWH ada pada Tabel 4.1.')
    L.tabel(['Ukuran', 'Nilai'], [
        ['Baris fakta stok harian', '73.590 (110 produk x 669 hari)'],
        ['Hari tercatat / hari buka / hari toko tutup', '669 / 657 / 12'],
        ['Hari dengan data cuaca dan kalender', '669 dan 669 (cakupan 100%)'],
        ['Hari libur sekolah terverifikasi positif', '56'],
        ['Total produksi masuk', '778.906 unit'],
        ['Total terjual', '775.284 unit'],
        ['Penjualan pelanggan', '651.438 unit'],
        ['Produk ditarik', '123.846 unit (15,9% dari produksi)'],
        ['Nilai produk ditarik pada harga jual', 'sekitar Rp3,69 miliar'],
        ['Kejadian produk habis', '4.067'],
        ['Sell-through', '83,6%'],
    ], 'Ringkasan isi data warehouse', lebar=[3, 3], rata=['l', 'r'])
    L.p('Persentase ditarik 15,9% sedikit berbeda dengan 15,8% pada laporan analisis visual sebelumnya karena laporan ini menyertakan kategori bahan baku. Tanpa kategori itu angkanya menjadi 15,8%, sama dengan laporan sebelumnya.')
    L.h3('Uji Kegagalan API dan Fallback')
    L.p('Ketahanan terhadap kegagalan sumber eksternal diuji dengan menjalankan task `sync_sumber_api` pada mode kegagalan buatan, yaitu setiap permintaan ke Open-Meteo dan Nager.Date dipaksa gagal. Hasilnya, kedua API tercatat gagal dengan kode `SIMULATED_API_FAILURE`, sistem beralih ke mode `CSV_FALLBACK` memakai *snapshot* terakhir yang lengkap, dan task tetap selesai dengan status SUCCESS. Kejadian itu tercatat di `dw.log_etl` sebagai batch 80 dengan status SUKSES, satu baris ditandai, dan keterangan "API gagal; snapshot terakhir yang lengkap dipakai" (Gambar 4.1). *Pipeline* tidak berhenti dan tidak mengisi data dengan tebakan.')
    L.gambar(IMG + 'ds_log_fallback.png', 'Riwayat proses ETL di dashboard: batch 80 tercatat dengan keterangan API gagal', lebar_cm=15.5)
    L.h3('Retry, Pencatatan, dan Pemulihan')
    L.p('Mekanisme *retry* juga teramati pada kejadian nyata. Pada satu *run*, task `transform_clean` gagal dengan kode `TRANSFORM_ALREADY_RUNNING` karena ada proses transform lain yang sedang berjalan, lalu dicoba ulang otomatis oleh Airflow dan berhasil. Penelusuran melalui `log_etl` menunjukkan proses lain itu berasal dari DAG versi lama yang masih aktif. DAG lama tersebut kemudian dihapus, dan sejak itu *run* terjadwal berjalan tanpa bentrokan. Kejadian ini menunjukkan bahwa *advisory lock* mencegah dua transform menulis bersamaan, dan pencatatan proses memungkinkan akar masalahnya ditemukan.')
    L.p('Uji pemulihan menghasilkan backup berukuran 16,5 MB yang tersimpan di bucket `backup` beserta *checksum* SHA-256, dan uji restore ke database terpisah menghasilkan jumlah baris yang sama dengan catatan saat backup (`RESTORE_VERIFIED_OK`). Instalasi dari nol juga diuji: database kosong yang dibangun dari skrip inisialisasi repositori menghasilkan struktur tabel dan *view* yang identik dengan DWH yang berjalan, sehingga sistem dapat dibangun ulang oleh siapa pun yang mengunduh repositori.')
    L.h2('Uji Skala')
    L.p('Uji skala menjawab rumusan masalah ketiga. Dataset diperbesar dengan menggandakan setiap produk sebanyak k kali dengan kode produk baru, sementara deret hariannya tetap, sehingga setiap salinan tetap lolos aturan kualitas. Kode yang diuji adalah kode pipeline itu sendiri, pada database baru yang terpisah dari DWH berjalan, dengan lingkungan 2 inti CPU dan 8 GB RAM. Kebenaran hasil diperiksa di setiap ukuran: total penjualan di tabel fakta selalu tepat k x 651.438. Hasilnya ada pada Tabel 4.2 dan Gambar 4.2.')
    L.tabel(['Faktor', 'Baris fakta', 'Ingestion (dtk)', 'Transform (dtk)', 'Load DWH (dtk)', '5 kueri mart (dtk)', 'Total (dtk)', 'Memori transform', 'Ukuran DWH'], [
        ['1x', '73.590', '11,9', '16,8', '2,0', '2,0', '30,9', '0,4 GB', '100 MB'],
        ['5x', '367.950', '62,4', '80,4', '9,4', '6,7', '152,9', '1,9 GB', '477 MB'],
        ['10x', '735.900', '114,5', '168,2', '20,8', '14,6', '305,0', '3,7 GB', '947 MB'],
        ['15x', '1.103.850', '181,7', '244,3', '27,1', '21,6', '454,9', '5,6 GB', '1.404 MB'],
    ], 'Hasil uji skala pipeline', lebar=[0.7, 1.1, 0.9, 0.9, 0.9, 0.9, 0.8, 1, 0.9], rata=['c'] + ['r'] * 8)
    L.gambar(IMG + 'grafik_uji_skala.png', 'Waktu proses dan memori transform terhadap jumlah baris', lebar_cm=16.5)
    L.p('Tiga temuan dapat ditarik. Pertama, waktu proses naik linear, sekitar 412 detik per satu juta baris (R² = 1,00), dan pada 1,1 juta baris seluruh proses masih selesai dalam sekitar 7,5 menit, jauh di bawah jeda jadwal harian. Kedua, lima *view* mart yang dibaca *dashboard* dan model tetap cepat, dengan total 21,6 detik pada ukuran terbesar. Ketiga, batas pertama arsitektur ini adalah memori, bukan waktu. Tahap transform memuat seluruh baris ke memori sekaligus, sekitar 5,1 GB per satu juta baris, sehingga dengan batas memori Docker 8 GB batasnya tercapai di sekitar 1,59 juta baris atau 22 kali data sekarang. Bila data tumbuh melewati ukuran itu, transform perlu diproses per potongan atau dipindahkan ke mesin kolumnar seperti DuckDB atau Spark, dan *ingestion* dapat memakai perintah `COPY` karena tahap itu menyumbang 40% waktu.')
    L.h2('Hasil Eksperimen Machine Learning')
    L.h3('Perbandingan Model')
    L.p('Tabel 4.3 membandingkan keempat model pada periode uji 20 Juni sampai 31 Oktober 2026 (14.740 baris). WAPE total harian adalah galat dari total seluruh produk per hari, yang relevan untuk perencanaan bahan dan tenaga secara keseluruhan.')
    L.tabel(['Model', 'MAE', 'RMSE', 'R²', 'WAPE', 'WAPE total harian'], [
        ['Seasonal naive 7 hari', '4,024', '7,336', '0,715', '43,28%', '16,01%'],
        ['Rata-rata bergerak 7 hari (MA7)', '3,344', '6,110', '0,803', '35,97%', '19,16%'],
        ['XGBoost tanpa fitur eksternal', '2,931', '5,316', '0,851', '31,53%', '13,25%'],
        ['**XGBoost dengan cuaca dan kalender (terpilih)**', '**2,926**', '**5,291**', '**0,852**', '**31,48%**', '**13,49%**'],
    ], 'Perbandingan model pada periode uji', lebar=[2.6, 0.8, 0.8, 0.8, 0.9, 1.2], rata=['l', 'r', 'r', 'r', 'r', 'r'])
    L.gambar(IMG + 'perbandingan_model_wape.png', 'Perbandingan WAPE antarmodel', lebar_cm=13)
    L.p('Kedua varian XGBoost lebih akurat dari kedua *baseline* pada semua metrik. Dibandingkan MA7, WAPE turun dari 35,97% menjadi 31,48%, dan pada total harian galatnya turun dari 19,16% menjadi 13,49%. Varian dengan cuaca dan kalender terpilih sesuai aturan yang ditetapkan di muka, yaitu WAPE terendah. Gambar 4.4 dan 4.5 memperlihatkan seberapa dekat prediksi dengan penjualan sebenarnya.')
    L.gambar(IMG + 'aktual_vs_prediksi_total_harian.png', 'Aktual dan prediksi total penjualan harian pada periode uji', lebar_cm=16)
    L.gambar(IMG + 'scatter_aktual_prediksi.png', 'Sebaran aktual terhadap prediksi per produk per hari', lebar_cm=11)
    L.h3('Uji Signifikansi')
    L.p('Selisih WAPE yang kecil belum tentu nyata. Karena itu dilakukan uji *bootstrap* per tanggal sebanyak 2.000 kali. Selisih disebut bermakna bila selang kepercayaan 95% tidak memuat nol. Hasilnya ada pada Tabel 4.4.')
    L.tabel(['Perbandingan', 'Selisih WAPE', 'Selang 95%', 'Kesimpulan'], [
        ['MA7 dibanding XGBoost tanpa eksternal', '4,45 poin', '3,45 sampai 5,48', 'bermakna'],
        ['MA7 dibanding XGBoost dengan eksternal', '4,50 poin', '3,56 sampai 5,50', 'bermakna'],
        ['XGBoost tanpa dibanding dengan eksternal', '0,05 poin', '-0,27 sampai 0,37', 'tidak bermakna'],
    ], 'Uji signifikansi selisih WAPE', lebar=[2.8, 1, 1.4, 1.2], rata=['l', 'r', 'c', 'c'])
    L.p('Keunggulan XGBoost atas MA7 nyata. Sebaliknya, selisih antara kedua varian XGBoost pada periode uji utama tidak bermakna, sehingga laporan ini tidak mengklaim bahwa fitur eksternal membantu pada periode tersebut. Penyebabnya dapat dijelaskan oleh uji pergeseran distribusi Kolmogorov-Smirnov: periode uji jatuh pada musim kemarau, dengan rata-rata curah hujan 1,07 mm dibanding 10,50 mm pada data latih, kelembapan 70,3% dibanding 85,8%, dan suhu maksimum 34,4°C dibanding 31,1°C. Pada periode yang hampir tanpa hujan, fitur cuaca memang tidak punya banyak informasi untuk ditambahkan.')
    L.h3('Backtest dan Uji Musiman')
    L.p('*Backtest rolling-origin* pada tiga jendela 60 hari berurutan memastikan keunggulan model bukan kebetulan satu periode. Hasilnya pada Tabel 4.5 menunjukkan XGBoost unggul 4 sampai 5 poin WAPE atas MA7 di ketiga jendela.')
    L.tabel(['Periode uji', 'MA7', 'XGBoost tanpa eksternal', 'XGBoost dengan eksternal'], [
        ['5 Mei sampai 3 Juli 2026', '41,18%', '36,10%', '36,17%'],
        ['4 Juli sampai 1 September 2026', '35,51%', '30,70%', '30,48%'],
        ['2 September sampai 31 Oktober 2026', '36,40%', '32,15%', '32,35%'],
    ], 'WAPE backtest rolling-origin', lebar=[2.4, 1, 1.6, 1.6], rata=['l', 'r', 'r', 'r'])
    L.gambar(IMG + 'backtest_rolling_origin.png', 'WAPE setiap model pada tiga jendela backtest', lebar_cm=13)
    L.p('Uji musiman menjawab pertanyaan yang tidak dapat dijawab periode uji utama, yaitu bagaimana model berperilaku saat pola permintaan berubah tajam. Model dilatih sampai 14 Februari 2026 lalu diuji pada 15 Februari sampai 10 April 2026, periode yang mencakup Ramadan dan Lebaran. Hasilnya pada Tabel 4.6 menunjukkan varian dengan cuaca dan kalender paling akurat, dengan galat total harian 21,45% dibanding 23,91% tanpa fitur eksternal dan 26,78% untuk MA7. Pada periode hari besar, fitur kalender terbukti berguna, dan inilah alasan varian ini dipakai untuk perencanaan.')
    L.tabel(['Model', 'WAPE', 'WAPE total harian'], [
        ['MA7', '41,22%', '26,78%'],
        ['XGBoost tanpa eksternal', '38,21%', '23,91%'],
        ['XGBoost dengan cuaca dan kalender', '36,91%', '21,45%'],
    ], 'Hasil uji musiman Ramadan dan Lebaran 2026', lebar=[3, 1.2, 1.6], rata=['l', 'r', 'r'])
    L.gambar(IMG + 'uji_musiman_ramadan_lebaran.png', 'Aktual dan prediksi pada periode Ramadan dan Lebaran 2026', lebar_cm=16)
    L.h3('Kepentingan Fitur dan Galat per Kategori')
    L.p('Gambar 4.8 memperlihatkan kontribusi setiap kelompok fitur pada model terpilih, diukur dengan *gain*. Atribut produk menyumbang 51,9% dan riwayat penjualan 32,6%, artinya model terutama belajar bahwa setiap produk punya tingkat penjualannya sendiri, lalu menyesuaikannya dengan riwayat terbaru. Cuaca menyumbang 6,4%, kalender dasar 5,4%, hari libur dan Ramadan 2,5%, serta riwayat penarikan dan habis 1,3%.')
    L.gambar(IMG + 'kepentingan_fitur_kelompok.png', 'Kepentingan kelompok fitur pada model terpilih', lebar_cm=13)
    L.tabel(['Kategori', 'Penjualan aktual', 'WAPE MA7', 'WAPE model terpilih'], [
        ['Soft cookies', '32.348', '30,0%', '25,0%'], ['Cupcake', '14.416', '28,9%', '24,5%'],
        ['Dessert & pastry', '28.034', '34,8%', '30,7%'], ['Brownies', '5.881', '36,2%', '32,0%'],
        ['Slice', '18.558', '37,5%', '32,1%'], ['Bahan baku', '1.813', '30,3%', '31,0%'],
        ['Cake utuh', '30.202', '42,6%', '38,5%'], ['Minuman', '3.112', '43,8%', '39,3%'],
        ['Kue kering', '2.664', '66,9%', '62,7%'],
    ], 'Galat per kategori pada periode uji', lebar=[1.8, 1.4, 1.2, 1.6], rata=['l', 'r', 'r', 'r'])
    L.p('Model lebih akurat dari MA7 di delapan dari sembilan kategori. Galat terbesar ada pada kue kering, yang penjualannya kecil dan sangat musiman, sehingga persen galatnya besar walau selisih unitnya kecil. Hanya pada bahan baku MA7 sedikit lebih baik, dengan selisih 0,7 poin pada penjualan yang kecil.')
    L.h2('Hasil Dashboard')
    L.p('Bagian ini memperlihatkan *dashboard* yang berjalan pada data DWH. Setiap tab menjawab satu jenis keputusan, sesuai Tabel 3.6.')
    L.gambar(IMG + 'ds_header.png', 'Tampilan utama dashboard dengan KPI dan filter', lebar_cm=16)
    L.gambar(IMG + 'ds_produksi.png', 'Tab Produksi: tren harian produksi, penjualan, dan penarikan', lebar_cm=15.5)
    L.gambar(IMG + 'ds_penarikan.png', 'Tab Penarikan: nilai penarikan per kategori dan status produksi per produk', lebar_cm=15.5)
    L.gambar(IMG + 'ds_libur.png', 'Tab Cuaca dan kalender: kenaikan penjualan per hari libur', lebar_cm=15.5)
    L.gambar(IMG + 'ds_prediksi.png', 'Tab Prediksi: aktual dan prediksi total seluruh produk per hari', lebar_cm=15.5)
    L.gambar(IMG + 'ds_simulasi.png', 'Tab Simulasi: perkiraan satu produk untuk 24 Oktober 2026 beserta angka aktualnya', lebar_cm=15.5)
    L.gambar(IMG + 'ds_kualitas.png', 'Tab Kualitas data: status pelanggaran dan riwayat proses ETL', lebar_cm=15.5)
    L.h2('Insight')
    L.p('Dari DWH dan hasil model dirumuskan lima *insight*. Setiap angka di bawah berasal dari kueri pada DWH (`sql/17_angka_insight.sql`) dan dapat dicek ulang di *dashboard*.')
    L.h3('Penarikan Terkonsentrasi pada Sedikit Kategori dan Produk')
    L.p('Soft cookies dan cupcake menyumbang 47,2% dari seluruh unit ditarik. Cupcake menarik 26,8% dari produksinya, tertinggi di antara kategori utama. Di tingkat produk, lima produk saja menyumbang 40,9% penarikan (Gambar 4.16), dipimpin cupcake chocolate yang menarik 12.623 unit atau 30,7% dari produksinya, disusul soft cookies black (11.294 unit), soft cookies (9.420), soft cookies red velvet (9.235), dan cupcake vanilla (8.019). Secara keseluruhan 61 dari 110 produk menarik minimal 10% produksinya.')
    L.gambar(IMG + 'ds_top_ditarik.png', 'Produk penyumbang penarikan terbesar di dashboard', lebar_cm=15.5)
    L.h3('Kelebihan Produksi Terjadi di Hari Kerja')
    L.p('Pada Senin sampai Kamis, 18,2% sampai 20,6% produksi tidak terjual pada hari yang sama, sedangkan pada Sabtu dan Minggu hanya 13,0% dan 10,5% (Gambar 4.17 memperlihatkan rinciannya per kategori). Penjualan naik dari 791 unit per hari pada Senin menjadi 1.245 unit pada Sabtu, tetapi produksi tidak mengikuti kenaikan itu secara sepadan. Pasangan kategori dan hari dengan kelebihan terbesar adalah cupcake pada Senin sampai Rabu (31% sampai 32% produksi tidak terjual) dan brownies pada Selasa (31,6%). Artinya jadwal produksi belum disesuaikan dengan pola mingguan permintaan.')
    L.gambar(IMG + 'ds_heatmap.png', 'Kelebihan produksi per kategori dan hari di dashboard', lebar_cm=11)
    L.h3('Ada Produk yang Justru Kekurangan')
    L.p('Berlawanan dengan dua *insight* sebelumnya, 14 produk habis pada minimal 15% hari buka. Delapan di antaranya menarik kurang dari 10% produksinya, sehingga masalah utamanya adalah kekurangan. IceBerg burnt cheesecake (D11cm) habis pada 230 hari buka (35,0%) dengan hanya 14 unit ditarik selama 22 bulan, dan cakekinian matcha (slice) habis pada 187 hari (28,5%) dengan 1 unit ditarik. Enam produk lain berstatus kelebihan dan sering habis, misalnya banana cake (B) yang habis pada 25,0% hari buka tetapi juga menarik 32% produksinya. Pola ini menandakan produksinya tidak stabil: terlalu banyak di sebagian hari dan terlalu sedikit di hari lain.')
    L.tabel(['Produk', 'Kategori', 'Hari habis', '% hari buka', 'Status'], [
        ['IceBerg Burnt Cheesecake (D11cm)', 'Cake utuh', '230', '35,0%', 'cenderung kurang'],
        ['Cakekinian Matcha (Slice)', 'Slice', '187', '28,5%', 'cenderung kurang'],
        ['Banana Cake (B)', 'Cake utuh', '164', '25,0%', 'kelebihan dan sering habis'],
        ['Chocolate Cake (Caramel)', 'Cake utuh', '155', '23,6%', 'cenderung kurang'],
        ['Coffee Vanilla Latte', 'Minuman', '146', '22,2%', 'cenderung kurang'],
    ], 'Lima produk paling sering habis', lebar=[2.6, 1.1, 0.9, 0.9, 1.8], rata=['l', 'l', 'r', 'r', 'l'])
    L.h3('Kalender Lebih Berpengaruh daripada Cuaca')
    L.p('Hari khusus menggeser permintaan jauh lebih besar dari cuaca. Dibandingkan hari biasa (rata-rata 886 unit per hari), penjualan pada akhir pekan 34,1% lebih tinggi, pada libur nasional 35,3%, dan selama Ramadan 34,1% (Gambar 4.18). Sebagian libur nasional jatuh di akhir pekan, jadi efek murni setiap libur dibaca pada grafik kenaikan per hari libur di *dashboard* (Gambar 4.12), yang membandingkan setiap libur dengan hari yang sama di pekan sekitarnya. Ramadan juga mengubah komposisi permintaan: kue kering naik 155,6% atau sekitar 2,5 kali lipat, kategori lain naik 17,7% sampai 27,1%, dan minuman justru turun 5,1%. Cuaca tetap berpengaruh tetapi lebih kecil. Rata-rata penjualan turun dari 1.003 unit pada hari tidak hujan menjadi 853 unit pada hujan sedang dan 726 unit pada hujan lebat. Hari dengan curah hujan di atas 20 mm (81 hari) penjualannya 15,0% lebih rendah dari hari kering, dengan korelasi curah hujan dan penjualan harian sebesar -0,25.')
    L.gambar(IMG + 'ds_cuaca_khusus.png', 'Penjualan menurut kondisi cuaca dan hari khusus di dashboard', lebar_cm=15.5)
    L.h3('Model Dapat Menjadi Dasar Rencana Produksi Harian')
    L.p('Bila pada periode uji toko memproduksi sesuai usulan model, yaitu prediksi ditambah cadangan 10%, total produksi menjadi 147.670 unit, atau 9,2% lebih sedikit dari produksi yang benar-benar dibuat (162.635 unit). Pada saat yang sama, kelebihan harian turun 60% (dari 69.672 menjadi 27.575 unit) dan kekurangan harian turun 62% (dari 44.065 menjadi 16.933 unit), seperti pada Tabel 4.9. Perhitungan ini membandingkan produksi dan penjualan per produk per hari tanpa memperhitungkan stok sisa hari sebelumnya, sehingga angkanya dibaca sebagai arah perbaikan, bukan janji penghematan yang pasti.')
    L.tabel(['Ukuran pada periode uji (134 hari)', 'Kebiasaan toko', 'Usulan model', 'Perubahan'], [
        ['Total produksi', '162.635', '147.670', '-9,2%'],
        ['Kelebihan harian (diproduksi tetapi tidak terjual)', '69.672', '27.575', '-60%'],
        ['Kekurangan harian (permintaan tidak terpenuhi)', '44.065', '16.933', '-62%'],
    ], 'Kebiasaan produksi toko dibanding usulan model', lebar=[3.2, 1.2, 1.2, 1], rata=['l', 'r', 'r', 'r'])
    L.h2('Rekomendasi')
    L.p('Rekomendasi pada Tabel 4.10 disusun langsung dari kelima *insight*. Setiap rekomendasi disertai cara memantaunya di *dashboard*, sehingga dampaknya dapat diukur setelah diterapkan.')
    L.tabel(['No', 'Rekomendasi', 'Dasar', 'Cara memantau di dashboard'], [
        ['1', 'Turunkan produksi cupcake dan soft cookies secara bertahap, dimulai dari lima produk penyumbang penarikan terbesar, misalnya 10% per dua pekan sambil memantau kejadian habis.', 'Insight 1', 'Tab Penarikan: produk penyumbang penarikan dan status produksi'],
        ['2', 'Terapkan jadwal produksi berbeda per hari: pangkas volume Senin sampai Kamis, terutama cupcake dan brownies, dan alihkan kapasitas ke Jumat sampai Minggu.', 'Insight 2', 'Tab Produksi: heatmap kelebihan produksi per kategori dan hari'],
        ['3', 'Naikkan produksi delapan produk berstatus cenderung kurang, dimulai dari IceBerg burnt cheesecake dan cakekinian matcha, lalu stabilkan produksi enam produk yang tidak stabil.', 'Insight 3', 'Tab Penarikan: status produksi; KPI kejadian stok habis'],
        ['4', 'Susun rencana produksi berbasis kalender: tambah stok kue kering sejak awal Ramadan, kurangi minuman selama Ramadan, naikkan produksi menjelang libur dan akhir pekan, dan turunkan sedikit bila diramalkan hujan deras.', 'Insight 4', 'Tab Cuaca dan kalender: kenaikan penjualan per hari libur'],
        ['5', 'Pakai tab Simulasi setiap sore untuk menyusun rencana produksi esok hari seluruh produk, dengan cadangan awal 10% yang disesuaikan per produk.', 'Insight 5', 'Tab Simulasi: rencana seluruh produk dan unduhan CSV; tab Prediksi untuk akurasi'],
    ], 'Rekomendasi produksi', lebar=[0.4, 3.4, 0.8, 2.2], rata=['c', 'l', 'c', 'l'])

    L.h2('Kesesuaian dengan Kriteria Kelayakan')
    L.p('Tabel 4.11 memetakan setiap komponen kelayakan fungsional pada lembar persetujuan UAS ke bagian laporan dan bukti yang dapat diperiksa. Tabel 4.12 merangkum hasil pengujian non-fungsional beserta angka pengukurannya.')
    L.tabel(['No', 'Komponen', 'Bukti di laporan', 'Bukti yang dapat dijalankan'], [
        ['1', 'Business problem dan justifikasi big data', 'Subbab 1.1 sampai 1.3; penilaian 5V pada Tabel 2.2', 'Uji skala `tools/uji_skala.py`'],
        ['2', 'Data sources dan ingestion', 'Subbab 2.3 dan 3.2; Gambar 3.2 dan 3.3', '`Run_Ingestion.ps1`; tabel `staging.ingestion_file` (hash SHA-256 setiap berkas)'],
        ['3', 'Data lake raw, staging, curated', 'Subbab 3.1; Tabel 3.1; Gambar 3.1', 'Bucket MinIO `raw`; skema `staging` (raw dan clean); skema `dw` dan `mart`'],
        ['4', 'ETL/ELT dan orkestrasi', 'Subbab 2.9, 3.3, dan 3.5; Gambar 2.4, 3.7, 3.8', 'DAG harian 8 task, retry, callback, `dw.log_etl`'],
        ['5', 'Data quality, governance, security', 'Subbab 2.7 dan 3.3; Tabel 3.2 dan 3.3; Gambar 3.4', 'Quality gate 5 pemeriksaan; `staging.staging_reject_log`; kredensial hanya di `.env`'],
        ['6', 'Data warehouse dan data mart', 'Subbab 2.5 dan 3.4; Gambar 2.2 dan 3.6; Tabel 3.4', 'Skema galaxy 5 fakta, 11 dimensi; `Verify_Load.sql`'],
        ['7', 'Machine learning', 'Subbab 2.10 dan 3.6; Tabel 3.5; Gambar 3.9', '`Run_ML.ps1`; task `latih_model` membaca `mart.v_ml_dataset`'],
        ['8', 'Evaluasi model dan drift', 'Subbab 4.3; Tabel 4.3 sampai 4.7', 'Uji bootstrap, backtest, uji musiman, uji Kolmogorov-Smirnov'],
        ['9', 'Scalability, performance, recovery', 'Subbab 2.8, 4.1, dan 4.2; Tabel 4.2; Gambar 3.10 dan 4.1', '`Backup_DWH.ps1`, `Restore_Test.ps1`, uji fallback API'],
        ['10', 'Dashboard, insight, reproducibility', 'Subbab 3.7, 4.4 sampai 4.6; Lampiran', 'Dashboard Streamlit; README dan skrip `Run_*.ps1` di repositori'],
    ], 'Pemetaan kriteria kelayakan fungsional', lebar=[0.4, 1.9, 2.3, 2.6], rata=['c', 'l', 'l', 'l'])
    L.tabel(['Kategori', 'Hasil pengukuran'], [
        ['Performa pipeline', 'Seluruh pipeline pada data sekarang (73.590 baris) selesai dalam 30,9 detik: ingestion 11,9 detik, transform 16,8 detik, load 2,0 detik. Lima kueri mart 2,0 detik. Pelatihan dan evaluasi model sekitar 45 detik.'],
        ['Scalability', 'Waktu proses naik linear sampai 15 kali data (1,1 juta baris, 454,9 detik). Batas pertama adalah memori transform di sekitar 1,59 juta baris pada memori 8 GB.'],
        ['Reliability', 'Retry otomatis teramati pada kejadian TRANSFORM_ALREADY_RUNNING; fallback API berhasil (batch 80); berkas yang identik dengan muatan sebelumnya dilewati sehingga data tidak dimuat dua kali; restore menghasilkan jumlah baris identik.'],
        ['Data quality dan akurasi', 'Rekonsiliasi jumlah baris dan total penjualan antara snapshot bersih dan tabel fakta sama persis; angka KPI dashboard sama dengan hasil kueri DWH.'],
        ['Reproducibility', 'Database kosong yang dibangun dari skrip inisialisasi menghasilkan struktur identik dengan DWH berjalan; langkah menjalankan ada di README dan Lampiran.'],
        ['Dashboard dan UI/UX', 'Enam tab sesuai jenis keputusan, filter periode, kategori, lokasi, dan produk, simulasi produksi interaktif, serta tabel data di bawah setiap grafik.'],
    ], 'Hasil pengujian non-fungsional', lebar=[1.6, 5], rata=['l', 'l'])

def bab5(L):
    L.bab('Kesimpulan dan Saran')
    L.h2('Kesimpulan')
    L.poin([
        '*Pipeline big data* end-to-end berhasil dibangun dan berjalan otomatis setiap hari melalui Apache Airflow, dari sinkronisasi API, *ingestion* ke *data lake*, transform dengan aturan kualitas, *quality gate*, pemuatan DWH berskema *galaxy*, validasi, sampai pelatihan model. Keandalannya terbukti: batch rusak ditolak tanpa menyentuh DWH, kegagalan API ditangani dengan *fallback* yang tercatat, task yang gagal dicoba ulang otomatis, dan backup dapat dipulihkan dengan jumlah baris yang identik.',
        'Model XGBoost dengan fitur cuaca dan kalender mencapai WAPE 31,48%, MAE 2,926, RMSE 5,291, dan R² 0,852 pada periode uji, lebih baik secara bermakna dari *baseline* rata-rata 7 hari (WAPE 35,97%). Keunggulan ini konsisten di tiga jendela *backtest*. Fitur eksternal tidak memberi perbedaan bermakna pada periode uji yang kering, tetapi memberi galat terendah pada periode Ramadan dan Lebaran (21,45% berbanding 26,78% untuk MA7 pada total harian).',
        'Arsitektur yang dibangun sanggup menampung 15 kali volume data sekarang (1,1 juta baris) dengan waktu proses yang naik linear, sekitar 7,5 menit untuk seluruh pipeline. Batas pertamanya adalah memori tahap transform, yang akan tercapai di sekitar 1,59 juta baris pada memori 8 GB.',
        'Lima *insight* utama adalah: penarikan terkonsentrasi pada soft cookies dan cupcake (47,2% unit ditarik); kelebihan produksi terjadi di hari kerja (18% sampai 21% produksi Senin sampai Kamis tidak terjual); 14 produk sering habis, delapan di antaranya berstatus cenderung kurang; kalender, terutama Ramadan dan akhir pekan, lebih berpengaruh dari cuaca; dan usulan model memangkas kelebihan serta kekurangan harian sekitar 60% dengan produksi 9,2% lebih sedikit. Dari kelima *insight* itu disusun lima rekomendasi yang dapat dipantau di *dashboard*.',
    ], bernomor=True)
    L.h2('Saran')
    L.poin([
        'Ubah tahap transform menjadi pemrosesan per potongan atau pindahkan ke mesin kolumnar seperti DuckDB atau Spark sebelum data mendekati 20 kali ukuran sekarang, dan gunakan perintah `COPY` pada tahap *ingestion*.',
        'Gunakan ramalan cuaca, bukan cuaca tercatat, saat model dipakai untuk merencanakan hari esok, lalu ukur ulang akurasinya pada kondisi tersebut.',
        'Hubungkan sistem langsung ke sistem kasir agar data stok masuk setiap hari tanpa ekspor manual, sehingga *velocity* data benar-benar harian.',
        'Lengkapi data libur sekolah dan tambahkan data biaya produksi agar nilai penarikan dapat dihitung pada biaya, bukan harga jual.',
        'Terapkan rekomendasi secara bertahap pada beberapa produk lebih dulu, lalu bandingkan persentase ditarik dan kejadian habis sebelum dan sesudahnya melalui *dashboard*.',
        'Jadwalkan backup DWH secara otomatis di Airflow agar titik pemulihan tidak bergantung pada backup manual.',
    ], bernomor=True)


def pustaka(L):
    L.bab_tanpa_nomor('Daftar Pustaka')
    L.pustaka([
        'Avishan, F., Yanıkoğlu, İ., & Soysal, M. (2025). Adaptive optimization approach for production and distribution planning of perishable food products under demand uncertainty. *Annals of Operations Research*. https://doi.org/10.1007/s10479-025-06552-5',
        'Badorf, F., & Hoberg, K. (2020). The impact of daily weather on retail sales: An empirical study in brick-and-mortar stores. *Journal of Retailing and Consumer Services, 52*, 101921.',
        'Chen, T., & Guestrin, C. (2016). XGBoost: A scalable tree boosting system. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 785-794. https://doi.org/10.1145/2939672.2939785',
        'Efron, B., & Tibshirani, R. J. (1993). *An introduction to the bootstrap*. Chapman & Hall.',
        'Gandomi, A., & Haider, M. (2015). Beyond the hype: Big data concepts, methods, and analytics. *International Journal of Information Management, 35*(2), 137-144. https://doi.org/10.1016/j.ijinfomgt.2014.10.007',
        'Hai, R., Koutras, C., Quix, C., & Jarke, M. (2023). Data lakes: A survey of functions and systems. *IEEE Transactions on Knowledge and Data Engineering, 35*(12), 12571-12590. https://doi.org/10.1109/TKDE.2023.3270101',
        'Hersbach, H., Bell, B., Berrisford, P., et al. (2020). The ERA5 global reanalysis. *Quarterly Journal of the Royal Meteorological Society, 146*(730), 1999-2049. https://doi.org/10.1002/qj.3803',
        'Hyndman, R. J., & Koehler, A. B. (2006). Another look at measures of forecast accuracy. *International Journal of Forecasting, 22*(4), 679-688. https://doi.org/10.1016/j.ijforecast.2006.03.001',
        'Kimball, R., & Ross, M. (2013). *The data warehouse toolkit: The definitive guide to dimensional modeling* (3rd ed.). Wiley.',
        'Kolassa, S., & Schütz, W. (2007). Advantages of the MAD/MEAN ratio over the MAPE. *Foresight: The International Journal of Applied Forecasting, 6*, 40-43.',
        'Laney, D. (2001). *3D data management: Controlling data volume, velocity, and variety*. META Group.',
        'Motamedi, Li, & Down. (2026). Optimal ordering policy for perishable products by incorporating demand forecasts. *European Journal of Operational Research, 329*(1), 124-137.',
        'Obermair, A., Holzapfel, A., & Kuhn, H. (2023). Operational planning for public holidays in grocery retailing: Managing the grocery retail rush. *Operations Management Research, 16*(2). https://doi.org/10.1007/s12063-022-00342-z',
        'Tashman, L. J. (2000). Out-of-sample tests of forecasting accuracy: An analysis and review. *International Journal of Forecasting, 16*(4), 437-450. https://doi.org/10.1016/S0169-2070(00)00065-0',
        'United Nations Environment Programme. (2024). *Food waste index report 2024: Think eat save, tracking progress to halve global food waste*. UNEP.',
        'Apache Software Foundation. (n.d.). *Apache Airflow documentation*. https://airflow.apache.org/docs/',
        'MinIO. (n.d.). *MinIO object storage documentation*. https://min.io/docs/',
        'Nager.Date. (n.d.). *Public holiday API*. https://date.nager.at/',
        'Open-Meteo. (n.d.). *Historical weather API*. https://open-meteo.com/',
        'PostgreSQL Global Development Group. (n.d.). *PostgreSQL 16 documentation*. https://www.postgresql.org/docs/16/',
        'Streamlit. (n.d.). *Streamlit documentation*. https://docs.streamlit.io/',
    ])


def lampiran(L):
    L.bab_tanpa_nomor('Lampiran')
    L.nbab = 'L'; L.n_gambar = 0; L.n_tabel = 0
    L.d.add_paragraph('Lampiran 1. Lembar Konsultasi', style='LapH2')
    L.tempat_gambar('Pindai atau foto lembar konsultasi dengan dosen, lalu sisipkan di sini.', 'Lembar konsultasi', tinggi_cm=12)
    L.d.add_paragraph('Lampiran 2. Struktur Repositori', style='LapH2')
    L.tabel(['Folder atau berkas', 'Isi'], [
        ['dags/', 'DAG Airflow pipeline harian (8 task)'],
        ['src/', 'Ingestion, adapter API, transform dan aturan kualitas, task Airflow, pipeline ML, backup dan restore'],
        ['sql/', 'DDL staging, dw, dan mart; pemuatan DWH; migrasi; verifikasi; kueri angka insight'],
        ['sql/init/', 'Skrip inisialisasi DWH yang dijalankan otomatis saat database pertama kali dibuat'],
        ['dashboard/', 'Aplikasi Streamlit, gaya tampilan, modul simulasi, aset gambar, Dockerfile'],
        ['data/', 'Dataset sumber, snapshot sumber eksternal, dan keluaran ML'],
        ['dokumentasi/', 'Bukti validasi setiap tahap, disaster recovery, verifikasi ML, simulasi produksi, uji skala dan 5V'],
        ['tools/', 'Skrip uji skala'],
        ['docker-compose.yml, requirements.txt, .env.example', 'Definisi layanan, dependensi Python, dan contoh variabel lingkungan tanpa nilai rahasia'],
        ['Run_*.ps1, Backup_DWH.ps1, Restore_Test.ps1', 'Skrip PowerShell untuk menjalankan pipeline, migrasi, ML, dashboard, backup, dan uji restore'],
    ], 'Struktur repositori', lebar=[2.4, 4])
    L.p('Tautan repositori GitHub: (isi tautan repositori di sini)', gaya='LapIsiRata')
    L.d.add_paragraph('Lampiran 3. Cara Menjalankan', style='LapH2')
    L.kode('''copy .env.example .env          # isi seluruh nilai lebih dulu
docker compose up -d            # membangun DWH, MinIO, Airflow, dan dashboard
.\\Run_Pipeline.ps1              # API -> data lake -> staging -> clean
.\\Run_Load.ps1                  # muat dimensi dan fakta DWH
.\\Run_ML.ps1                    # latih dan evaluasi model
.\\Run_Dashboard.ps1             # dashboard di http://localhost:8501
.\\Backup_DWH.ps1                # backup ke MinIO
.\\Restore_Test.ps1              # uji restore ke database terpisah''')
    L.p('Setelah semua berjalan, DAG harian di Airflow (http://localhost:8080) menjalankan seluruh tahap tersebut secara otomatis setiap pukul 02:00 WITA.', gaya='LapIsiRata')
    L.d.add_paragraph('Lampiran 4. Sumber Data', style='LapH2')
    L.poin(['Data stok harian dan master produk: data toko, periode 1 Januari 2025 sampai 31 Oktober 2026 (`data/raw_sources/`).',
            'Cuaca harian Banjarbaru: Open-Meteo Historical Weather API, https://open-meteo.com/',
            'Hari libur nasional: Nager.Date API, https://date.nager.at/, dilengkapi kalender resmi cuti bersama, Ramadan, dan libur sekolah.'])
