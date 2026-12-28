# Simulasi rencana produksi pada dashboard

Tab **Simulasi produksi** memakai model yang sudah dilatih untuk menjawab pertanyaan utama toko:
berapa yang harus diproduksi pada tanggal tertentu. Tab ini punya dua bagian, satu produk dan seluruh
produk. Masing-masing punya isiannya sendiri.

## Bagian 1: satu produk

| Masukan | Keterangan |
|---|---|
| Produk | satu SKU dari 110 produk |
| Model | default model terpilih di tabel evaluasi (XGBoost dengan cuaca dan kalender); varian tanpa fitur eksternal tersedia sebagai pembanding |
| Tanggal | mulai 40 hari sesudah awal data sampai 14 hari sesudah data terakhir |
| Asumsi permintaan 28 hari terakhir | pengali 0,6 sampai 1,5 untuk menguji keadaan permintaan naik atau turun; hanya berlaku untuk tanggal sesudah data terakhir |
| Cadangan produksi | 0 sampai 50 persen di atas perkiraan, default 10 persen |
| Keadaan hari: libur nasional, cuti bersama, Ramadan, suhu maksimum, curah hujan | terisi otomatis, lihat di bawah |

Keluaran: perkiraan penjualan, usulan produksi (perkiraan ditambah cadangan), nilainya pada harga jual,
rata-rata penjualan 28 hari terakhir sebagai pembanding, dan grafik 30 hari terakhir disambung jalur
perkiraan.

## Bagian 2: rencana seluruh produk

Masukannya sendiri: tanggal rencana, model, cadangan, dan keadaan hari dengan isian otomatis yang sama.
Seluruh 110 produk dihitung dalam satu bingkai data, lalu disusun menjadi daftar usulan produksi yang
bisa diunduh sebagai CSV. Daftar itu memuat perkiraan penjualan, usulan produksi, rata-rata produksi 28
hari terakhir, dan selisih keduanya, sehingga terlihat produk mana yang sebaiknya dikurangi atau
ditambah. Waktu hitungnya sekitar 0,2 detik untuk satu hari ke depan.

## Isian keadaan hari yang otomatis

| Tanggal yang dipilih | Kalender | Cuaca |
|---|---|---|
| Di dalam periode data | diambil dari DWH dan dikunci | diambil dari DWH dan dikunci |
| Sesudah data terakhir | diisi hari biasa, karena kalender di DWH berakhir 31 Oktober 2026; bisa diubah | diambil dari Open-Meteo (arsip untuk tanggal yang sudah lewat, ramalan untuk yang belum), dengan lokasi dan variabel yang sama dengan pipeline; bisa diubah |
| Sesudah data terakhir, Open-Meteo tidak bisa dihubungi | sama seperti di atas | rata-rata bulan yang sama dari data sebelumnya; bisa diubah |

Keterangan di bawah isian selalu menyebut sumber yang sedang dipakai. Kalau varian tanpa fitur
eksternal yang dipilih, isian dikunci karena varian itu tidak membacanya. Kalau tanggalnya hari khusus,
dashboard mengingatkan bahwa pada uji Ramadan dan Lebaran 2026 varian dengan cuaca dan kalender lebih
akurat (galat total harian 21,5 persen berbanding 23,9 persen). Angka pembanding ini dibaca dari tabel
evaluasi model, bukan ditulis tetap di kode.

## Cara perhitungannya

Kalau tanggal masih di dalam periode data, prediksi dibuat satu langkah memakai riwayat, cuaca, dan
kalender yang tercatat, lalu dibandingkan dengan penjualan sebenarnya. Asumsi permintaan tidak
diterapkan di sini, supaya angka aktual yang ditampilkan tetap angka asli.

Kalau tanggal sesudah data terakhir, prediksi dibuat berulang hari demi hari. Hasil hari pertama
dipakai sebagai riwayat untuk hari kedua, dan seterusnya, karena seluruh fitur model berasal dari
hari-hari sebelumnya. Makin jauh tanggalnya, makin besar ketidakpastiannya, dan dashboard menyatakan
hal itu di layar. Untuk hari yang belum terjadi, jumlah penarikan memakai rata-rata 28 hari terakhir
produk itu, dan penanda stok habis dianggap tidak terjadi.

## Satu sumber kode fitur

Modul `dashboard/simulasi.py` mengimpor `src/ml_pipeline.py` dan memakai fungsi pembentuk fitur yang
sama persis dengan saat pelatihan. Folder `src` dipasang ke container dashboard, jadi tidak ada dua
salinan kode fitur yang bisa berbeda diam-diam.

Model dimuat sebagai `Booster` XGBoost, bukan `XGBRegressor`, karena `XGBRegressor` membutuhkan
scikit-learn yang tidak dipasang di container dashboard. Keduanya membaca berkas model yang sama dan
memakai seluruh pohon, sehingga hasilnya identik. Versi XGBoost dikunci pada 3.4.1 di container ML dan
dashboard supaya berkas model yang ditulis salah satu pasti terbaca oleh yang lain.

SKU, kategori produk, dan lokasi simpan masuk ke model sebagai variabel kategorikal. `simulasi.py`
selalu menyamakan daftar kategori dengan dataset penuh, walau simulasi hanya membawa satu SKU, sebagai
pengaman bila pemetaan kategori berbeda pada versi pustaka lain.

## Pemeriksaan yang dijalankan

| Pemeriksaan | Hasil |
|---|---|
| Prediksi lewat Booster sama dengan lewat XGBRegressor | lolos, selisih 0 untuk 110 SKU pada kedua varian |
| Prediksi jalur simulasi sama dengan jalur pipeline ML pada baris yang sama | lolos, selisih 0 |
| Rencana harian pada tanggal historis sama dengan jalur pipeline ML | lolos, selisih 0 untuk seluruh 110 SKU |
| Daftar fitur pada berkas model sama dengan yang diharapkan dashboard | diperiksa saat model dimuat, memunculkan kesalahan kalau berbeda |
| Dashboard berjalan tanpa scikit-learn | lolos, diuji dengan scikit-learn sengaja dimatikan |
| Isian otomatis: tanggal historis terkunci dan sesuai DWH; tanggal ke depan mengambil Open-Meteo, lalu rata-rata bulanan bila gagal | lolos (Open-Meteo diuji dengan jawaban tiruan di lingkungan uji) |
| Asumsi permintaan tidak mengubah angka aktual pada tanggal historis | lolos |

## Contoh hasil

Angka contoh tidak dicantumkan di sini karena akan berubah setiap kali model dilatih ulang. Untuk
melihat hasil terbaru, buka tab Simulasi produksi, pilih produk dan tanggal, lalu tekan Hitung
perkiraan.
