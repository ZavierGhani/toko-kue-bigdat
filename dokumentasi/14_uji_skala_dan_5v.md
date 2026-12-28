# 14. Uji skala dan argumen 5V Big Data

Dokumen ini menjawab dua pertanyaan. Pertama, apakah proyek ini layak disebut Big Data. Kedua, sampai ukuran berapa arsitekturnya masih sanggup, dan bagian mana yang pertama kali menjadi batas.

## 1. Uji skala

### Cara uji

- Kode yang diuji adalah kode pipeline itu sendiri: `ingest_raw.run`, `transform_clean.database_transform`, `etl_tasks.quality_gate`, `sql/12_load_dimensi_produk.sql`, `sql/11_load_dwh.sql`, dan lima view mart yang dibaca dashboard dan ML.
- Dataset diperbesar dengan menggandakan setiap SKU sebanyak k kali dengan kode SKU baru. Deret harian setiap salinan sama dengan aslinya, jadi jumlah hari tetap 669 dan setiap salinan tetap lolos aturan kualitas (neraca stok, kesinambungan hari, grain unik).
- Setiap ukuran memakai database baru yang dibangun dari `sql/init/00_bangun_dwh.sql`, terpisah dari DWH yang sedang berjalan.
- Unggahan ke MinIO diganti klien tiruan, sehingga waktu ingestion di bawah tidak termasuk waktu unggah berkas. Semua tahap lain berjalan apa adanya.
- Lingkungan: 2 inti CPU, 8 GB RAM, PostgreSQL 16 dengan pengaturan bawaan.
- Kebenaran hasil diperiksa: total penjualan pelanggan di tabel fakta selalu tepat k × 651.438.

### Hasil

| Faktor | Baris fakta | SKU | Ingestion (dtk) | Transform (dtk) | Load DWH (dtk) | 5 kueri mart (dtk) | Total pipeline (dtk) | Memori puncak transform | Ukuran DWH |
|---|---|---|---|---|---|---|---|---|---|
| 1× | 73.590 | 110 | 11,9 | 16,8 | 2,0 | 2,0 | 30,9 | 0,4 GB | 100 MB |
| 5× | 367.950 | 550 | 62,4 | 80,4 | 9,4 | 6,7 | 152,9 | 1,9 GB | 477 MB |
| 10× | 735.900 | 1.100 | 114,5 | 168,2 | 20,8 | 14,6 | 305,0 | 3,7 GB | 947 MB |
| 15× | 1.103.850 | 1.650 | 181,7 | 244,3 | 27,1 | 21,6 | 454,9 | 5,6 GB | 1.404 MB |

Data lengkap: `hasil_uji_skala.csv`. Grafik: `grafik_uji_skala.png`.

![Grafik uji skala](grafik_uji_skala.png)

### Temuan

1. **Waktu naik linear.** Total pipeline sekitar 412 detik per satu juta baris (R² = 1,00). Pada 15× atau 1,1 juta baris, seluruh proses masih selesai dalam sekitar 7,5 menit. Jadwal harian pukul 02:00 WITA masih jauh dari batas.
2. **Kueri mart tetap cepat.** Lima view yang dipakai dashboard dan ML selesai dalam total 21,6 detik pada 15×. Masing-masing di bawah 10 detik.
3. **Batas pertama adalah memori transform, bukan waktu.** Transform memuat seluruh baris mentah ke memori Python sekaligus, sekitar 5,1 GB per satu juta baris. Dengan batas memori Docker Desktop 8 GB, batas itu tercapai di sekitar 1,59 juta baris (sekitar 22× data sekarang). Gejala ini sudah pernah muncul di proyek ini: salah satu proses pipeline dihentikan sistem karena kehabisan memori (kode keluar -9) sebelum memori Docker Desktop dinaikkan ke 8 GB.
4. **Langkah berikutnya bila data tumbuh melewati sekitar 20×:** transform per potongan (misalnya per bulan atau per 100 ribu baris) dengan grain yang tetap diperiksa lintas potongan, atau memindahkan transform ke mesin kolumnar seperti DuckDB atau Spark. Ingestion juga bisa memakai `COPY` PostgreSQL, bukan sisipan per 1.000 baris, karena tahap ini menyumbang 40% waktu.

## 2. Argumen 5V

| V | Penilaian | Bukti di proyek ini |
|---|---|---|
| Volume | Lemah untuk ukuran sekarang, arsitektur siap tumbuh | 73.590 baris fakta, 5,1 MB CSV, 100 MB DWH. Ukuran ini belum Big Data. Uji skala menunjukkan pipeline yang sama sanggup sampai 1,1 juta baris dengan waktu linear, dan batasnya sudah diketahui (memori transform, sekitar 1,59 juta baris pada 8 GB). |
| Variety | Kuat | Empat sumber dengan bentuk berbeda: CSV transaksi stok harian (12 kolom), CSV master produk, JSON Open-Meteo (cuaca harian), JSON Nager.Date ditambah berkas kalender resmi (libur nasional, cuti bersama, Ramadan, libur sekolah). Respons API mentah disimpan apa adanya di data lake MinIO, lalu diseragamkan di staging. |
| Velocity | Sedang | Pipeline berjalan otomatis setiap hari pukul 02:00 WITA lewat Airflow. Cuaca ditarik bertahap: hanya tanggal yang belum ada, ditambah tujuh hari terakhir untuk koreksi. Pemrosesannya batch harian, bukan streaming, dan itu cukup untuk keputusan produksi yang dibuat sekali sehari. |
| Veracity | Kuat | Quality gate memeriksa tipe data, grain unik, kesinambungan hari, neraca stok, dan aturan bisnis sebelum data menyentuh DWH. Batch yang melanggar ditolak utuh, contohnya batch dengan 1.335 baris gagal `ERROR:INTEGER`, dan DWH tetap memakai muatan bersih sebelumnya. Setiap berkas punya sidik SHA-256 dan lineage sampai baris sumber. Libur sekolah yang belum terverifikasi dibiarkan kosong (hanya 56 hari positif) dan tidak diisi 0. Saat API gagal, pipeline memakai snapshot terakhir yang lengkap dan mencatatnya di `dw.log_etl` (batch 80). |
| Value | Kuat | Model XGBoost menurunkan galat prediksi (WAPE) dari 36,0% (rata-rata 7 hari) menjadi 31,5%, selisih 4,5 poin yang bermakna secara statistik (selang kepercayaan 95%: 3,6 sampai 5,5 poin). Pada total harian, galat turun dari 19,2% menjadi 13,5%. Pada periode Ramadan dan Lebaran 2026, model dengan cuaca dan kalender paling akurat (21,5% berbanding 26,8% untuk rata-rata 7 hari). Hasilnya dipakai langsung di dashboard sebagai usulan produksi harian per produk, untuk menekan 123.846 unit yang ditarik (16% dari yang keluar dari rak). |

### Kesimpulan

Proyek ini paling kuat pada Variety, Veracity, dan Value: beragam sumber digabung secara terkendali, kualitasnya dijaga dengan gerbang yang bisa diaudit, dan hasilnya menghasilkan keputusan produksi yang terukur lebih baik dari cara sederhana. Volume sekarang masih kecil. Karena itu klaim yang dibuat bukan "datanya besar", tetapi "arsitekturnya siap tumbuh dan batasnya sudah diukur": waktu proses naik linear sampai 15 kali ukuran sekarang, dan titik yang perlu diubah lebih dulu sudah diketahui.

## 3. Mengulang uji

Skrip uji: `tools/uji_skala.py`. Jalankan di PostgreSQL terpisah, bukan di DWH yang sedang berjalan, karena skrip membuat dan menghapus database `skala_<k>`.

```bash
python tools/uji_skala.py 5
```
