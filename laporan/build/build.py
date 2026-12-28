import sys; sys.path.insert(0, '/tmp/lap/build')
from lib import Laporan
import konten1, konten2, konten3
U = '/tmp/lap/user/'
# gambar dari pengguna: keterangan -> (berkas, lebar cm)
DARI_PENGGUNA = {
    'Arsitektur dan alur data end-to-end': ('arsitektur.png', 16.5),
    'Konsol MinIO dengan bucket data lake': ('minio.png', 16),
    'Skema galaxy data warehouse': ('skema.png', 16),
    'Container sistem yang berjalan di Docker': ('docker.png', 15.5),
    'Urutan task DAG harian beserta batas waktunya': ('dag.png', 16.5),
    'Kode pengunduhan dan validasi API cuaca Open-Meteo': ('kode_cuaca.png', 14.5),
    'Kode validasi API hari libur Nager.Date': ('kode_libur.png', 15),
    'Kode quality gate sebelum pemuatan DWH': ('kode_qg.png', 16),
    'Hasil pipeline raw sampai clean beserta verifikasinya': ('pipeline.png', 15.5),
    'Kode SQL pembuatan tabel fakta stok harian': ('kode_ddl.png', 15.5),
    'Kode definisi DAG Airflow': ('kode_dag.png', 13.5),
    'Tampilan DAG pada Apache Airflow': ('airflow.png', 16),
    'Hasil backup dan uji restore DWH': ('backup.png', 16),
    'Kode baseline, metrik evaluasi, dan pembagian data menurut waktu': ('kode_ml.png', 15.5),
}
L = Laporan('/tmp/lap/build/template.docx')
asli = L.tempat_gambar
def tempat_atau_gambar(petunjuk, ket, tinggi_cm=7):
    if ket in DARI_PENGGUNA:
        f, w = DARI_PENGGUNA[ket]
        return L.gambar(U + f, ket, lebar_cm=w)
    return asli(petunjuk, ket, tinggi_cm)
L.tempat_gambar = tempat_atau_gambar
konten1.depan(L); konten1.bab1(L); konten1.bab2(L)
konten2.bab3(L)
konten3.bab4(L); konten3.bab5(L); konten3.pustaka(L); konten3.lampiran(L)
out = '/tmp/lap/build/UAS_BI_2410817210014_ZavierPutraNataGhani.docx'
L.simpan(out)
print('placeholder:', len(L.placeholder)); print('\n'.join(L.placeholder))
