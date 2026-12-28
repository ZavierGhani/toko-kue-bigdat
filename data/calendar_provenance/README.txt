KALENDER OLILACAKES — 1 JANUARI 2025 SAMPAI 31 OKTOBER 2026

File utama: kalender_nasional_2025-01-01_2026-10-31.csv
669 tanggal berurutan, satu baris per tanggal; tanggal ISO YYYY-MM-DD.
Encoding UTF-8 BOM, delimiter koma. Boolean 0/1.

ASAL DATA
Libur nasional dan cuti bersama ditranskripsi dari publikasi resmi pemerintah,
kemudian diperluas menjadi kalender harian dengan Python. Tanggal 18 Agustus
2025 dimasukkan sebagai CUTI BERSAMA, bukan libur nasional.
Daftar peristiwa lengkap 2025/2026 disertakan terpisah (termasuk tanggal di luar
periode analisis). URL sumber dan hasil pemeriksaan ada dalam JSON.
Tanggal verifikasi: 15 Desember 2026.

BATASAN DAN ATURAN PEMAKAIAN
1. is_weekend = Sabtu atau Minggu. Tidak menyatakan toko tutup.
2. Libur nasional dan cuti bersama adalah dua indikator berbeda.
   Cuti bersama juga tidak berarti Olilacakes pasti tutup.
3. is_masa_ujian, jenis_ujian, dan is_libur_sekolah sengaja KOSONG untuk seluruh
   tanggal. Belum ada kalender sekolah tertentu yang terverifikasi dan disepakati
   sebagai cakupan analisis. Kosong berarti UNKNOWN, bukan false/0.
   Jangan mengisi otomatis dengan 0 atau memakai fitur ini sebagai label faktual.
4. File baru ini belum dimuat ke DWH dan tidak mengganti file kalender lama.
   Ingestion perlu disesuaikan agar cuti bersama, nilai unknown, dan metadata sumber
   dipertahankan. Jangan langsung menjalankan loader yang mengubah kosong ke 0.
5. Hari akhir pekan dihitung dari tanggal. Hari libur dari daftar resmi yang dibaca.
   Ini kalender nasional retrospektif; untuk backtest prediksi ketat, tanggal
   pengumuman perubahan juga perlu diperhitungkan (contoh tambahan 18 Agustus 2025).
6. Pengunduhan cuaca belum berhasil: akses layanan cuaca ditolak izin browser.
   Paket ini berisi kalender nasional saja, bukan data cuaca atau kalender sekolah lengkap.

REPRODUKSI
Jalankan python build_calendar.py. Hanya pustaka standar Python yang diperlukan.
