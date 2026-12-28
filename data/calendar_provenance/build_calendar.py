import csv
import datetime as dt
import hashlib
import json
import pathlib
import zipfile

OUT = pathlib.Path(__file__).resolve().parent / 'kalender_olilacakes'
OUT.mkdir(exist_ok=True)
SOURCES = {
 'skb2025': 'https://setkab.go.id/pemerintah-tetapkan-hari-libur-nasional-dan-cuti-bersama-tahun-2025/',
 'perubahan2025': 'https://kemenkopmk.go.id/index.php/pemerintah-tetapkan-cuti-bersama-18-agustus-2025-untuk-peringatan-hut-ke-80-ri',
 'skb2026': 'https://www.setneg.go.id/baca/index/inilah_skb_3_menteri_libur_nasional_dan_cuti_bersama_2026',
}
# Manually transcribed from the official sources above, then expanded per date.
HOLIDAYS = {
2025: {
'01-01':'Tahun Baru Masehi','01-27':'Isra Mikraj','01-29':'Tahun Baru Imlek',
'03-29':'Hari Suci Nyepi','03-31':'Idulfitri','04-01':'Idulfitri',
'04-18':'Wafat Yesus Kristus','04-20':'Paskah','05-01':'Hari Buruh',
'05-12':'Waisak','05-29':'Kenaikan Yesus Kristus','06-01':'Hari Lahir Pancasila',
'06-06':'Iduladha','06-27':'Tahun Baru Islam','08-17':'Kemerdekaan RI',
'09-05':'Maulid Nabi Muhammad','12-25':'Natal'},
2026: {
'01-01':'Tahun Baru Masehi','01-16':'Isra Mikraj','02-17':'Tahun Baru Imlek',
'03-19':'Hari Suci Nyepi','03-21':'Idulfitri','03-22':'Idulfitri',
'04-03':'Wafat Yesus Kristus','04-05':'Paskah','05-01':'Hari Buruh',
'05-14':'Kenaikan Yesus Kristus','05-27':'Iduladha','05-31':'Waisak',
'06-01':'Hari Lahir Pancasila','06-16':'Tahun Baru Islam','08-17':'Kemerdekaan RI',
'08-25':'Maulid Nabi Muhammad','12-25':'Natal'}}
LEAVE = {
2025: {'01-28':'Imlek','03-28':'Nyepi','04-02':'Idulfitri','04-03':'Idulfitri',
'04-04':'Idulfitri','04-07':'Idulfitri','05-13':'Waisak','05-30':'Kenaikan Yesus Kristus',
'06-09':'Iduladha','08-18':'Kemerdekaan RI','12-26':'Natal'},
2026: {'02-16':'Imlek','03-18':'Nyepi','03-20':'Idulfitri','03-23':'Idulfitri',
'03-24':'Idulfitri','05-15':'Kenaikan Yesus Kristus','05-28':'Iduladha','12-24':'Natal'}}
names = ['Senin','Selasa','Rabu','Kamis','Jumat','Sabtu','Minggu']
start, end = dt.date(2025,1,1), dt.date(2026,10,31)
rows=[]
events=[]
for y in (2025,2026):
 for kind, lookup in [('libur_nasional',HOLIDAYS[y]),('cuti_bersama',LEAVE[y])]:
  for md,name in lookup.items():
   date=f'{y}-{md}'
   source='perubahan2025' if date=='2025-08-18' else f'skb{y}'
   events.append({'tanggal':date,'jenis':kind,'nama':name,'source_id':source,'source_url':SOURCES[source]})
for i in range((end-start).days+1):
 d=start+dt.timedelta(days=i); md=d.strftime('%m-%d')
 national=HOLIDAYS[d.year].get(md,''); leave=LEAVE[d.year].get(md,'')
 rows.append({'tanggal':d.isoformat(),'hari':names[d.weekday()], 'is_weekend':int(d.weekday()>=5),
 'is_libur_nasional':int(bool(national)), 'nama_libur':national,
 'is_cuti_bersama':int(bool(leave)), 'nama_cuti_bersama':leave,
 'is_masa_ujian':'','jenis_ujian':'','is_libur_sekolah':'',
 'status_kalender_sekolah':'belum_terverifikasi', 'sumber_kalender_nasional':f'skb{d.year}',
 'sumber_cuti_bersama':'perubahan2025' if d.isoformat()=='2025-08-18' else f'skb{d.year}',
 'tanggal_verifikasi':'2026-12-15'})
assert len(rows)==669 and len({r['tanggal'] for r in rows})==669
assert len(HOLIDAYS[2025])==17 and len(LEAVE[2025])==11
assert len(HOLIDAYS[2026])==17 and len(LEAVE[2026])==8
assert next(r for r in rows if r['tanggal']=='2025-08-18')['is_cuti_bersama']==1
assert all(r['is_masa_ujian']=='' and r['is_libur_sekolah']=='' for r in rows)
def write_csv(name,data):
 with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
write_csv('kalender_nasional_2025-01-01_2026-10-31.csv',rows)
write_csv('daftar_libur_dan_cuti_2025_2026.csv',events)
report={'periode_awal':str(start),'periode_akhir':str(end),'jumlah_hari':len(rows),
 'duplikat_tanggal':0,'tanggal_hilang':0,
 'libur_nasional_dalam_periode':sum(r['is_libur_nasional'] for r in rows),
 'cuti_bersama_dalam_periode':sum(r['is_cuti_bersama'] for r in rows),
 'hari_weekend':sum(r['is_weekend'] for r in rows),
 'status_sekolah':'Belum terverifikasi; nilai kosong berarti unknown, bukan 0.',
 'sumber':SOURCES,'tanggal_verifikasi':'2026-12-15'}
(OUT/'validasi_dan_sumber.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
(OUT/'README.txt').write_text('''KALENDER OLILACAKES — 1 JANUARI 2025 SAMPAI 31 OKTOBER 2026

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
''',encoding='utf-8')
(OUT/'build_calendar.py').write_bytes(pathlib.Path(__file__).read_bytes())
for filename in ['kalender_nasional_2025-01-01_2026-10-31.csv','daftar_libur_dan_cuti_2025_2026.csv']:
 with (OUT/filename).open(encoding='utf-8-sig',newline='') as f:
  assert list(csv.DictReader(f))
archive=OUT.parent/'kalender_olilacakes_2025_2026.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
 for p in OUT.iterdir(): z.write(p,p.name)
print(json.dumps(report,ensure_ascii=False))
print(str(archive),archive.stat().st_size,hashlib.sha256(archive.read_bytes()).hexdigest())
