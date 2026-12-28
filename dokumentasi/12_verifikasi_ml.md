# Verifikasi tahap Machine Learning

Dokumen ini mencatat hasil dan pemeriksaan tahap ML. Seluruh angka berasal dari keluaran
`src/ml_pipeline.py` pada dataset terakhir, periode 1 Januari 2025 sampai 31 Oktober 2026,
73.590 baris, 110 SKU.

## 1. Rancangan pengujian

Peramalan dibuat satu langkah ke depan. Data dibagi secara kronologis 80 banding 20 berdasarkan
tanggal, bukan secara acak, karena pembagian acak akan membocorkan masa depan ke data latih.

| | |
|---|---|
| Data latih | 1 Januari 2025 sampai 19 Juni 2026, 58.850 baris |
| Data uji | 20 Juni 2026 sampai 31 Oktober 2026, 14.740 baris |
| Penyetelan hiperparameter | 60 hari terakhir data latih, periode uji tidak disentuh |
| Aturan pemilihan | WAPE per SKU per hari terkecil pada periode uji, ditetapkan sebelum hasil dilihat |

## 2. Perbandingan model

| Model | MAE | RMSE | R kuadrat | WAPE | WAPE total harian |
|---|---|---|---|---|---|
| Seasonal naive, angka 7 hari lalu | 4,024 | 7,336 | 0,715 | 43,28% | 16,01% |
| Baseline rata-rata bergerak 7 hari | 3,344 | 6,110 | 0,803 | 35,97% | 19,16% |
| XGBoost tanpa fitur eksternal | 2,931 | 5,316 | 0,851 | 31,53% | 13,25% |
| XGBoost dengan fitur eksternal (terpilih) | 2,926 | 5,291 | 0,852 | 31,48% | 13,49% |

WAPE pada kolom kelima dihitung per SKU per hari. Kolom terakhir dihitung pada total seluruh produk
per hari, dan angkanya jauh lebih kecil karena kelebihan satu produk saling menutup dengan kekurangan
produk lain. Untuk keputusan produksi harian secara keseluruhan, kolom terakhir yang lebih relevan.

## 3. Apakah selisihnya berarti

Selisih WAPE diuji dengan bootstrap 2.000 ulangan. Pengambilan contoh ulang dilakukan per tanggal,
bukan per baris, karena galat pada hari yang sama saling berhubungan.

| Perbandingan | Selisih WAPE | Selang 95 persen | Kesimpulan |
|---|---|---|---|
| Baseline MA7 lawan XGBoost tanpa eksternal | 4,45 poin persen | 3,45 sampai 5,48 | berarti |
| Baseline MA7 lawan XGBoost dengan eksternal | 4,50 poin persen | 3,56 sampai 5,50 | berarti |
| XGBoost tanpa lawan dengan eksternal | 0,05 poin persen | -0,27 sampai 0,37 | belum berarti |

Pembacaan yang jujur: keunggulan XGBoost atas baseline nyata, sedangkan kedua varian XGBoost setara
pada periode uji utama. Aturan pemilihan memilih varian dengan fitur eksternal karena WAPE-nya paling
kecil, tetapi selisih 0,05 poin persen itu tidak boleh disebut sebagai bukti bahwa fitur eksternal
membantu. Pada total harian, varian tanpa fitur eksternal bahkan sedikit lebih baik, 13,25 persen
berbanding 13,49 persen.

## 4. Mengapa fitur eksternal tidak terlihat berguna di periode uji

Uji Kolmogorov-Smirnov membandingkan sebaran data latih dan data uji.

| Variabel | Rata-rata latih | Rata-rata uji | KS |
|---|---|---|---|
| penjualan_pelanggan | 8,74 | 9,30 | 0,022 |
| Curah hujan (mm) | 10,50 | 1,07 | 0,632 |
| Jam hujan | 9,89 | 2,69 | 0,593 |
| Kelembapan (persen) | 85,80 | 70,33 | 0,836 |
| Suhu maksimum (C) | 31,07 | 34,37 | 0,677 |
| Suhu minimum (C) | 23,50 | 23,73 | 0,246 |

Periode uji, 20 Juni sampai 31 Oktober 2026, jatuh di musim kemarau Banjarbaru. Rata-rata curah
hujannya 1,07 mm per hari, sepersepuluh dari periode latih. Fitur cuaca praktis tidak punya bahan
untuk dipakai di sana, dan itulah sebab kedua varian menjadi setara. Variabel target sendiri hampir
tidak bergeser, jadi persoalannya memang pada variabel cuaca, bukan pada perubahan perilaku penjualan.

## 5. Uji ketahanan

### Backtest rolling-origin

Satu titik potong tidak cukup untuk menilai kestabilan, jadi model diuji pada tiga periode berurutan
masing-masing 60 hari. Hiperparameter untuk backtest ditetapkan di muka dan sama untuk setiap lipatan,
supaya tidak ada informasi periode uji yang ikut memilih model.

| Periode uji | Baseline MA7 | XGBoost tanpa eksternal | XGBoost dengan eksternal |
|---|---|---|---|
| 5 Mei sampai 3 Juli 2026 | 41,18% | 36,10% | 36,17% |
| 4 Juli sampai 1 September 2026 | 35,51% | 30,70% | 30,48% |
| 2 September sampai 31 Oktober 2026 | 36,40% | 32,15% | 32,35% |
| Rata-rata | 37,69% | 32,99% | 33,00% |

XGBoost unggul di ketiga lipatan dengan selisih 4 sampai 5 poin persen terhadap baseline, jadi
keunggulannya bukan kebetulan satu periode. Kedua varian XGBoost tetap setara, dan itu masuk akal
karena ketiga lipatan juga jatuh di paruh kering tahun.

### Uji musiman Ramadan dan Lebaran 2026

Model dilatih memakai data sampai 14 Februari 2026 lalu diuji pada 15 Februari sampai 10 April 2026,
periode yang memuat Ramadan dan Lebaran sekaligus musim hujan. Hiperparameter disetel ulang di dalam
data latih periode ini saja, karena memakai hasil penyetelan uji utama berarti memakai jendela
validasi yang letaknya sesudah periode uji ini.

| Model | WAPE per SKU per hari | WAPE total harian |
|---|---|---|
| Baseline MA7 | 41,22% | 26,78% |
| XGBoost tanpa eksternal | 38,21% | 23,91% |
| XGBoost dengan eksternal | 36,91% | 21,45% |

Di sinilah fitur eksternal benar-benar terbukti berguna. Selisih 2,5 poin persen pada total harian
jauh lebih besar daripada 0,24 poin persen yang muncul di periode uji utama. Kesimpulan yang bisa
dipertahankan: cuaca dan kalender membantu pada periode hujan dan hari besar, tidak pada musim kemarau.

## 6. Kepentingan fitur

Diukur dari gain pada model XGBoost dengan fitur eksternal.

| Kelompok fitur | Kontribusi |
|---|---|
| Atribut produk | 51,86% |
| Riwayat penjualan, lag dan rolling | 32,64% |
| Cuaca dari Open-Meteo | 6,39% |
| Kalender dasar, hari dan bulan | 5,38% |
| Hari libur, cuti bersama, Ramadan, libur sekolah | 2,49% |
| Riwayat penarikan dan stok habis | 1,25% |

## 7. Galat per kategori produk

WAPE pada periode uji, model terpilih.

| Kategori | Baseline MA7 | Model terpilih |
|---|---|---|
| Soft cookies | 30,03% | 24,97% |
| Cupcake | 28,90% | 24,55% |
| Dessert dan pastry | 34,79% | 30,68% |
| Brownies | 36,18% | 31,99% |
| Slice | 37,54% | 32,12% |
| Cake utuh | 42,62% | 38,46% |
| Minuman | 43,75% | 39,28% |
| Kue kering | 66,93% | 62,75% |

Kue kering paling sulit diramal karena penjualannya jarang dan menumpuk menjelang Lebaran. Dalam
satuan unit galatnya kecil, hanya 2.664 unit terjual sepanjang periode uji, jadi angka persen yang
besar di sana tidak banyak berpengaruh pada keputusan produksi harian.

## 8. Pemeriksaan kebocoran data

Kebocoran berarti model memakai informasi yang belum tersedia saat peramalan dibuat. Pemeriksaan
berikut dijalankan terhadap kode pembentuk fitur, yang tidak berubah sejak diperiksa.

| Pemeriksaan | Hasil |
|---|---|
| `mart.v_ml_dataset` tidak memuat kolom `masuk`, `stok_awal`, maupun `terjual` | lolos, kolom hari berjalan memang tidak tersedia di sumber fitur |
| Daftar 21 fitur model tidak memuat kolom hari berjalan | lolos |
| `y_lag1`, `y_lag7`, `ditarik_lag1` identik dengan fungsi window SQL `lag()`, termasuk pola NULL-nya | lolos |
| Rata-rata bergerak 7 hari hanya memakai 7 hari sebelum hari target | lolos, dibandingkan dengan `rows between 7 preceding and 1 preceding` |
| Setiap SKU punya 669 hari penuh dan jarak antarbaris tepat satu hari | lolos, sehingga lag satu baris memang berarti lag satu hari |

## 9. Batas yang diakui

1. Variabel cuaca pada varian `dengan_eksternal` adalah nilai cuaca aktual hasil reanalisis Open-Meteo
   pada hari target, bukan ramalan cuaca. Pada penerapan nyata nilainya harus diganti dengan ramalan,
   yang punya galat sendiri, sehingga manfaat yang terukur di sini adalah batas atas.
2. Periode uji hanya dipakai satu kali untuk penilaian akhir. Penyetelan hiperparameter memakai 60 hari
   terakhir data latih.
3. Jumlah hari libur sekolah yang terverifikasi hanya 56 dari 669 hari. Sisanya tetap NULL dan tidak
   diubah menjadi 0, sehingga pengaruh variabel ini belum dapat dinilai penuh.
4. Model terpilih ditentukan aturan yang ditetapkan di muka, bukan oleh uji signifikansi. Uji
   signifikansi dipakai untuk menyatakan sejauh mana selisihnya boleh diklaim, dan jawabannya ada di
   bagian 3.

## 10. Cara mengulang pemeriksaan

```powershell
.\Run_ML.ps1
Get-Content -Raw .\sql\15_verifikasi_ml.sql | docker compose exec -T dwh-db sh -c 'exec psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

Perintah pertama melatih ulang dan menulis hasilnya ke `dw.fact_prediksi_penjualan` serta
`dw.hasil_evaluasi_model`, lalu menyimpan tabel pendukung ke `data/ml_output/`. Perintah kedua
memeriksa integritas hasil di DWH dan menghitung ulang metrik langsung dari tabel prediksi.
