PEMBARUAN KALENDER OLILACAKES - 15 DESEMBER 2026
STATUS: PARSIAL. Belum mencakup seluruh ujian dan libur SD/SMP/SMA 2025-2026.

CSV 669 hari tetap kompatibel dengan ingestion yang sudah terpasang.
CSV per jenjang berisi 2007 baris tanggal x SD/SMP/SMA.
Nilai 1 berarti ada bukti positif; kosong berarti belum terverifikasi, BUKAN 0.
is_libur_sekolah adalah libur khusus/semester minimal satu jenjang, terpisah dari
weekend, hari libur nasional dan cuti bersama. Bukan indikator semua sekolah libur.
Belajar mandiri Ramadan dicatat tersendiri, tidak dianggap libur.
Jendela asesmen SMA adalah rentang pedoman; bukan ujian aktual setiap hari.
Karena itu is_masa_ujian umum masih kosong. TKA/AN/Sulingjar tidak disamakan PAS.
Rencana Ramadan 2026 dari kalender SMA Juni 2025 tidak dipakai; rujukan lebih
baru adalah SEB nasional 2026. Libur semester tetap memakai kalender SMA.

YANG BELUM LENGKAP:
- Kalender SD dan SMP resmi/revisi Banjarbaru 2024/2025, 2025/2026, 2026/2027.
- Rekonsiliasi kalender SMA 2024/2025 versi revisi dan 2026/2027.
- Jadwal ujian aktual sekolah bila diperlukan sebagai fitur aktual.
Tautan kandidat ada di sumber_dan_keterbatasan.json, belum diterapkan sebagai fakta.

PEMASANGAN:
Ekstrak ZIP. Jalankan Install_Kalender_Parsial.ps1 dari folder hasil ekstraksi.
Lalu jalankan D:\toko-kue-bigdat\Run_Ingestion.ps1 seperti sebelumnya.
Pemasang mencadangkan CSV dan config yang diganti. Tidak menjalankan transform/DWH.
Ingestion mempertahankan raw kalender lama sebagai histori; ini normal.
Transform nanti WAJIB memilih SATU versi kalender sukses terbaru dari manifest,
bukan menggabungkan semua versi. Kolom jenjang tersimpan dalam source_payload.
File kalender_per_jenjang bukan input ingestion saat ini; ini rincian pendamping.
