"""Uji skala pipeline memakai kode pipeline yang sama:
ingestion -> transform + quality gate -> load dimensi dan fakta DWH -> kueri mart.

Pemakaian:  python tools/uji_skala.py <faktor>
Setiap SKU digandakan <faktor> kali dengan kode baru. Skrip membuat database baru skala_<faktor> dari
sql/init/00_bangun_dwh.sql, mengukur waktu tiap tahap, mencetak hasilnya sebagai JSON, lalu menghapus
database itu. Jalankan di PostgreSQL terpisah, bukan di DWH yang sedang berjalan.

Koneksi diatur lewat SKALA_PG_HOST, SKALA_PG_PORT, SKALA_PG_USER, SKALA_PG_PASSWORD.
Satu faktor per proses, supaya puncak memori tiap faktor terukur terpisah.
Unggahan ke MinIO diganti klien tiruan, jadi waktu ingestion tidak termasuk waktu unggah berkas.
"""
import csv, io, json, os, resource, shutil, subprocess, sys, time
from pathlib import Path
import tempfile
k = int(sys.argv[1])
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'data'; OUT = Path(tempfile.mkdtemp(prefix=f'skala_{k}_'))
HOST = os.getenv('SKALA_PG_HOST', 'localhost'); PORT = os.getenv('SKALA_PG_PORT', '5432')
USER = os.getenv('SKALA_PG_USER', 'postgres'); PASS = os.getenv('SKALA_PG_PASSWORD', '')
DB = f'skala_{k}'
PSQL = ['psql', '-h', HOST, '-p', PORT, '-U', USER, '-v', 'ON_ERROR_STOP=1', '-q']
os.environ.update(DWH_USER=USER, DWH_PASSWORD=PASS, DWH_HOST=HOST, DWH_PORT=PORT, DWH_DB=DB, PGPASSWORD=PASS)
sys.path.insert(0, str(ROOT / 'src'))

# ---- 1. dataset diperbesar: setiap SKU digandakan k kali dengan kode baru, deret hariannya tetap
cfg = json.loads((SRC / 'ingestion_sources.json').read_text(encoding='utf-8-sig'))
paths = {s['source']: SRC / s['path'] for s in cfg['sources']}
def salin(src, dst, ubah, kolom_id=None):
    with open(src, encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f); rows = list(r); head = r.fieldnames
    with open(dst, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, head); w.writeheader()
        n = len(rows)
        for j in range(k):
            for i, row in enumerate(rows):
                w.writerow(ubah(dict(row), j, i, n))
def ubah_sku(row, j, i, n):
    if j:
        row['SKU'] = f"{row['SKU']}R{j:02d}"; row['Nama_Produk'] = f"{row['Nama_Produk']} #{j}"
        if 'ID_Record' in row: row['ID_Record'] = str(int(row['ID_Record']) + j * n)
    return row
salin(paths['stok'], OUT / 'Data_harian.csv', ubah_sku)
salin(paths['master_sku'], OUT / 'Master_sku.csv', ubah_sku)
shutil.copy(paths['cuaca'], OUT / 'cuaca.csv'); shutil.copy(paths['kalender'], OUT / 'kalender.csv')
nama = {'stok': 'Data_harian.csv', 'master_sku': 'Master_sku.csv', 'cuaca': 'cuaca.csv', 'kalender': 'kalender.csv'}
for s in cfg['sources']: s['path'] = nama[s['source']]
(OUT / 'ingestion_sources.json').write_text(json.dumps(cfg), encoding='utf-8')
ukuran_csv = sum((OUT / v).stat().st_size for v in nama.values())

# ---- 2. database baru dari skrip inisialisasi yang sama dengan repo
subprocess.run(PSQL + ['-d', 'postgres', '-c', f'DROP DATABASE IF EXISTS {DB}', '-c', f'CREATE DATABASE {DB}'], check=True)
# Skrip init memanggil /sql/... (lokasi di container); di sini diarahkan ke folder sql repo.
init = (ROOT / 'sql' / 'init' / '00_bangun_dwh.sql').read_text(encoding='utf-8').replace('/sql/', str(ROOT / 'sql') + '/')
(OUT / 'init.sql').write_text(init, encoding='utf-8')
subprocess.run(PSQL + ['-d', DB, '-f', str(OUT / 'init.sql')], check=True, capture_output=True)

hasil = {'faktor': k}
def ukur(nama, fn):
    t = time.perf_counter(); r = fn(); hasil[nama] = round(time.perf_counter() - t, 2); return r

# ---- 3. ingestion (kode ingest_raw; unggah MinIO diganti klien tiruan karena MinIO tidak ada di sini)
import ingest_raw
class Klien:
    def put_object(self, *a, **kw): return None
asli = ingest_raw.connect_services
def tiruan():
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL
    url = URL.create('postgresql+psycopg2', username=USER, password=PASS, host=HOST, port=int(PORT), database=DB)
    return create_engine(url), Klien()
ingest_raw.connect_services = tiruan
import logging; logging.disable(logging.CRITICAL)
import contextlib
with contextlib.redirect_stdout(io.StringIO()):
    ukur('ingestion_detik', lambda: ingest_raw.run(OUT / 'ingestion_sources.json'))
    import transform_clean
    kode = ukur('transform_detik', lambda: transform_clean.database_transform(OUT / 'ingestion_sources.json', OUT / 'laporan.json'))
assert kode == 0, f'transform gagal kode {kode}'
import etl_tasks
etl_tasks.ROOT = OUT
ukur('quality_gate_detik', etl_tasks.quality_gate)

# ---- 4. load dimensi produk + fakta DWH
sql = ROOT / 'sql'
ukur('load_dwh_detik', lambda: (subprocess.run(PSQL + ['-d', DB, '-f', str(sql / '12_load_dimensi_produk.sql')], check=True, capture_output=True),
                                subprocess.run(PSQL + ['-d', DB, '-f', str(sql / '11_load_dwh.sql')], check=True, capture_output=True)))

# ---- 5. kueri yang dipakai dashboard dan ML
def kueri(q): return lambda: subprocess.run(PSQL + ['-d', DB, '-c', '\\o /dev/null', '-c', q], check=True)
for v in ['v_produksi_vs_penjualan', 'v_tren_mingguan', 'v_evaluasi_produksi_produk', 'v_stok_vs_cuaca_kalender', 'v_ml_dataset']:
    ukur(f'kueri_{v}_detik', kueri(f'SELECT * FROM mart.{v}'))

info = subprocess.run(PSQL + ['-d', DB, '-At', '-F', '|', '-c',
    "SELECT (SELECT count(*) FROM dw.fact_stokharian), (SELECT count(DISTINCT produk_key) FROM dw.fact_stokharian), "
    "pg_database_size(current_database()), pg_total_relation_size('dw.fact_stokharian'), "
    "(SELECT sum(penjualan_pelanggan) FROM dw.fact_stokharian)"], check=True, capture_output=True, text=True).stdout.strip().split('|')
hasil.update(baris_fakta=int(info[0]), sku=int(info[1]), ukuran_db_mb=round(int(info[2]) / 2**20, 1),
             ukuran_fakta_mb=round(int(info[3]) / 2**20, 1), ukuran_csv_mb=round(ukuran_csv / 2**20, 1),
             total_penjualan=int(info[4]),
             memori_puncak_mb=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 0))
print(json.dumps(hasil))
subprocess.run(PSQL + ['-d', 'postgres', '-c', f'DROP DATABASE {DB}'], check=True)
shutil.rmtree(OUT)
