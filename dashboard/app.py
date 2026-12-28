"""Dashboard toko kue: membaca data mart dan hasil model dari data warehouse.

Semua angka pada halaman ini dihitung langsung dari isi DWH, tidak ada angka yang ditulis tangan,
supaya tidak pernah berbeda dengan laporan.
"""
import base64
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from gaya import GAYA
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# Palet kategorikal dipakai dalam urutan tetap, satu warna satu makna, tidak diputar ulang.
# Keempatnya sudah lolos pemeriksaan kontras dan keterbacaan buta warna pada latar kartu #221A18.
C_BIRU, C_ORANYE, C_AQUA, C_KUNING = '#EA5C84', '#CC8A22', '#19A890', '#8E73DC'
TEKS, TEKS_2, GARIS = '#F7EEE7', '#B29A92', '#3A2D29'
KARTU, LATAR = '#221A18', '#17100E'
ST_BAIK, ST_WASPADA, ST_KRITIS = '#3FBF72', '#E0A93A', '#F0657F'

st.set_page_config(page_title='Production Wise · Dashboard Toko Kue', page_icon='🍰', layout='wide')
DIR_ASET = Path(os.getenv('DIR_ASET', '/app/aset'))


@st.cache_data(show_spinner=False)
def aset(nama: str) -> str:
    """Baca gambar sebagai data URI agar bisa dipakai langsung di dalam HTML kartu."""
    berkas = DIR_ASET / f'{nama}.png'
    if not berkas.exists():
        return ''
    return 'data:image/png;base64,' + base64.b64encode(berkas.read_bytes()).decode()


st.markdown(GAYA, unsafe_allow_html=True)


def kepala_tab(gambar: str, judul: str, keterangan: str):
    """Kepala tiap tab: satu ilustrasi karakter, satu judul, satu kalimat penjelas."""
    st.markdown(
        f'<div class="kepala-tab"><img src="{aset(gambar)}" alt=""><div>'
        f'<h2>{judul}</h2><p>{keterangan}</p></div></div>', unsafe_allow_html=True)


def kartu_kpi(kolom, label, nilai, catatan, gambar, warna):
    kolom.markdown(
        f'<div class="kpi" style="--aksen:{warna}"><img src="{aset(gambar)}" alt="">'
        f'<span class="kpi-label">{label}</span><span class="kpi-nilai">{nilai}</span>'
        f'<span class="kpi-catatan">{catatan}</span></div>', unsafe_allow_html=True)

# Kode pembentuk fitur dipakai bersama dengan pipeline ML supaya tidak ada dua versi yang bisa berbeda.
DIR_SRC = Path(os.getenv('DIR_SRC', '/app/src'))
DIR_MODEL = Path(os.getenv('DIR_MODEL', '/app/data/ml_output/models'))
sys.path.insert(0, str(DIR_SRC))
try:
    import ml_pipeline as mp
    import simulasi as sim
    SIMULASI_SIAP = True
    ALASAN_SIMULASI = ''
except Exception as galat:                                   # dashboard tetap jalan tanpa tab simulasi
    SIMULASI_SIAP, ALASAN_SIMULASI = False, str(galat)


# ----------------------------------------------------------------------------- koneksi dan data
@st.cache_resource
def get_engine():
    url = URL.create('postgresql+psycopg2', username=os.environ['DWH_USER'], password=os.environ.get('DWH_PASSWORD'),
                     host=os.getenv('DWH_HOST', 'dwh-db'), port=int(os.getenv('DWH_PORT', '5432')),
                     database=os.environ['DWH_DB'])
    return create_engine(url, pool_pre_ping=True)


@st.cache_data(ttl=600, show_spinner='Mengambil data dari data warehouse...')
def ambil(sql: str) -> pd.DataFrame:
    df = pd.read_sql(text(sql), get_engine())
    for kolom in df.columns:
        if kolom.startswith('tanggal') and df[kolom].dtype == 'object':
            df[kolom] = pd.to_datetime(df[kolom])
    return df


def rupiah(nilai: float) -> str:
    return 'Rp ' + f'{nilai:,.0f}'.replace(',', '.')


def tata_letak(fig, tinggi=330, judul_y=None, judul_x=None):
    """Sumbu dan kisi dibuat tipis supaya data yang menonjol, bukan rangkanya."""
    fig.update_layout(height=tinggi, margin=dict(l=10, r=10, t=34, b=10), plot_bgcolor='rgba(0,0,0,0)',
                      paper_bgcolor='rgba(0,0,0,0)', font=dict(color=TEKS, size=12, family='Inter'),
                      legend=dict(orientation='h', yanchor='bottom', y=1.03, x=0, font=dict(color=TEKS_2)),
                      hoverlabel=dict(bgcolor=KARTU, bordercolor='#5A3F3B', font_size=12,
                                      font_color=TEKS, font_family='Inter'),
                      hoverdistance=24, dragmode=False)
    fig.update_xaxes(showgrid=False, linecolor=GARIS, tickcolor=GARIS, title=judul_x,
                     title_font_color=TEKS_2, tickfont_color=TEKS_2)
    fig.update_yaxes(gridcolor=GARIS, zeroline=False, linecolor='rgba(0,0,0,0)', title=judul_y,
                     title_font_color=TEKS_2, tickfont_color=TEKS_2)
    return fig


def batang_h(y, x, warna=C_BIRU, teks=None, hover=None, customdata=None, tinggi=330, judul_x=None):
    """Batang mendatar dengan tebal yang menyisakan ruang, dan sumbu yang dilebihkan agar label
    di ujung batang tidak terpotong."""
    fig = go.Figure(go.Bar(x=x, y=y, orientation='h', marker_color=warna, text=teks,
                           textposition='outside' if teks is not None else 'none', textfont_color=TEKS_2,
                           cliponaxis=False, customdata=customdata,
                           hovertemplate=hover or '%{y}: %{x:,.0f}<extra></extra>'))
    fig.update_layout(bargap=0.45)
    batas = float(max(x)) if len(x) else 1.0
    fig.update_xaxes(range=[0, batas * (1.18 if teks is not None else 1.04)])
    fig = tata_letak(fig, tinggi, judul_x=judul_x)
    fig.update_layout(margin=dict(l=10, r=60, t=30, b=10))
    return fig


def tabel_data(df: pd.DataFrame, nama: str):
    """Setiap grafik disertai tampilan tabelnya, supaya tetap terbaca tanpa mengandalkan warna."""
    with st.expander(f'Lihat data: {nama}'):
        st.dataframe(df, use_container_width=True, hide_index=True)


BULAN_PENUH = ['Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September',
               'Oktober', 'November', 'Desember']
BULAN_ID = ['Jan', 'Feb', 'Mar', 'Apr', 'Mei', 'Jun', 'Jul', 'Agu', 'Sep', 'Okt', 'Nov', 'Des']


def bln(t, hari=False, tahun=True):
    """Tanggal pendek berbahasa Indonesia, misalnya '21 Mar 2026' atau 'Mar 2026'."""
    teks = f'{BULAN_ID[t.month - 1]}' + (f' {t.year}' if tahun else '')
    return f'{t.day:02d} {teks}' if hari else teks


def peristiwa_kalender(ck: pd.DataFrame, kal: pd.DataFrame) -> pd.DataFrame:
    """Kelompokkan tanggal khusus menjadi peristiwa, lalu bandingkan penjualannya dengan hari biasa.

    Acuan tiap tanggal: rata-rata penjualan hari yang sama (Senin dengan Senin, dan seterusnya) dalam
    rentang 42 hari sebelum dan sesudahnya, hanya dari hari biasa. Dengan begitu efek akhir pekan tidak
    tercampur ke efek libur. ck berisi penjualan tanpa hari toko tutup; kal berisi penanda kalender
    seluruh hari pada periode terpilih, termasuk hari tutup, supaya libur yang tokonya tutup tetap tampil.
    """
    if kal.empty:
        return pd.DataFrame()
    d = kal.sort_values('tanggal').reset_index(drop=True).copy()
    b = lambda kol: d[kol].fillna(False).astype(bool)
    khusus = b('is_libur_nasional') | b('is_cuti_bersama') | b('is_ramadhan') | b('is_libur_sekolah')
    biasa = ck[ck.tanggal.isin(d.tanggal[~khusus])][['tanggal', 'total_penjualan_pelanggan']]
    biasa = biasa.assign(dow=biasa.tanggal.dt.dayofweek)

    def acuan(t):
        r = biasa[(biasa.dow == t.dayofweek) & ((biasa.tanggal - t).abs() <= pd.Timedelta(days=42))]
        return r.total_penjualan_pelanggan.mean() if len(r) else np.nan

    kelompok = {}
    libur = d[b('is_libur_nasional')]
    for _, r in libur.iterrows():
        kelompok.setdefault(f'{r.nama_libur} {r.tanggal.year}', []).append(r.tanggal)
    for _, r in d[b('is_cuti_bersama') & ~b('is_libur_nasional')].iterrows():
        if libur.empty:
            kunci = f'Cuti bersama {r.tanggal.year}'
        else:
            dekat = libur.iloc[(libur.tanggal - r.tanggal).abs().argmin()]
            kunci = (f'{dekat.nama_libur} {dekat.tanggal.year}'
                     if abs((dekat.tanggal - r.tanggal).days) <= 7 else f'Cuti bersama {r.tanggal.year}')
        kelompok.setdefault(kunci, []).append(r.tanggal)
    for th, g in d[b('is_ramadhan')].groupby(d.tanggal.dt.year):
        kelompok[f'Ramadan {th}'] = list(g.tanggal)
    sekolah = d[b('is_libur_sekolah')].tanggal.sort_values()
    if not sekolah.empty:
        putus = (sekolah.diff().dt.days > 3).cumsum()
        for _, g in sekolah.groupby(putus):
            kelompok[f'Libur sekolah {bln(g.iloc[0])}'] = list(g)

    baris = []
    for nama, tgl in kelompok.items():
        tgl = sorted(set(tgl))
        buka = ck[ck.tanggal.isin(tgl)].copy()
        buka['acuan'] = pd.Series([acuan(t) for t in buka.tanggal], index=buka.index, dtype='float64')
        buka = buka.dropna(subset=['acuan'])
        aktual, dasar = buka.total_penjualan_pelanggan.sum(), buka.acuan.sum()
        mulai, akhir = tgl[0], tgl[-1]
        rentang = bln(mulai, True) if mulai == akhir else f'{bln(mulai, True, mulai.year != akhir.year)} – {bln(akhir, True)}'
        tgl_cuti = set(d[b('is_cuti_bersama')].tanggal)
        cuti = sum(1 for t in tgl if t in tgl_cuti)
        label = nama.rsplit(' ', 1)[0] if not nama.startswith('Libur sekolah') else 'Libur sekolah'
        label = f'{label} · {bln(mulai)}' + (f' (+{cuti} cuti)' if cuti and not nama.startswith(('Ramadan', 'Libur sekolah')) else '')
        baris.append({'peristiwa': nama, 'label': label, 'mulai': mulai, 'rentang': rentang,
                      'hari_buka': len(buka), 'rata_aktual': aktual / len(buka) if len(buka) else np.nan,
                      'rata_acuan': dasar / len(buka) if len(buka) else np.nan,
                      'perubahan': (aktual / dasar - 1) if dasar else np.nan})
    return pd.DataFrame(baris)


# ----------------------------------------------------------------------------- muat sekali
harian = ambil('SELECT * FROM mart.v_produksi_vs_penjualan')
cuaca = ambil('SELECT * FROM mart.v_stok_vs_cuaca_kalender')
# View ini bergrain hari x satuan, yaitu 669 hari dikali 7 satuan. Kolom cuaca dan kalender sama untuk
# setiap satuan pada hari yang sama, sedangkan kolom total harus dijumlahkan dulu agar menjadi per hari.
_sama = {k: (k, 'first') for k in ['nama_hari', 'is_weekend', 'is_libur_sekolah', 'dasar_libur_sekolah',
                                   'is_ramadhan', 'is_cuti_bersama', 'is_libur_nasional', 'nama_libur',
                                   'kondisi_cuaca', 'tempmax', 'tempmin', 'humidity', 'precip', 'precip_hours']}
_jumlah = {k: (k, 'sum') for k in ['total_masuk', 'total_terjual', 'total_ditarik', 'total_penjualan_pelanggan',
                                   'total_stok_akhir']}
cuaca_harian = cuaca.groupby('tanggal', as_index=False).agg(**_sama, **_jumlah)
mingguan = ambil('SELECT * FROM mart.v_tren_mingguan')
risiko = ambil('SELECT * FROM mart.v_risiko_kedaluwarsa')
evaluasi = ambil('SELECT * FROM mart.v_evaluasi_model')
harga = ambil('SELECT sku, MAX(harga_jual) AS harga_jual FROM mart.v_ml_dataset GROUP BY 1').set_index('sku').harga_jual
muatan = ambil("""SELECT status, waktu_mulai FROM dw.log_etl
                   WHERE nama_proses = 'load_dwh_v1' ORDER BY batch_id DESC LIMIT 1""")

# ----------------------------------------------------------------------------- filter
# Aturan yang sama untuk semua filter: kosong berarti semua. Pilihan produk mengikuti kategori dan lokasi
# yang dipilih, dan seluruh halaman memakai satu himpunan produk (sku_aktif) agar tidak ada tab yang
# diam-diam mengabaikan filter.
st.sidebar.markdown(
    f'<div class="merek"><img src="{aset("kpi_penjualan")}" alt="">'
    f'<div><b>Toko Kue</b><span>Banjarbaru</span></div></div>', unsafe_allow_html=True)

tgl_min, tgl_maks = harian.tanggal.min().date(), harian.tanggal.max().date()
PRESET = ['Seluruh periode', '30 hari terakhir', '90 hari terakhir', '6 bulan terakhir',
          'Tahun 2025', 'Tahun 2026', 'Pilih sendiri']
sku_lokasi = risiko.drop_duplicates('sku').set_index('sku').lokasi_simpan
sku_kategori = harian.drop_duplicates('sku').set_index('sku').kategori_produk
sku_nama = harian.drop_duplicates('sku').set_index('sku').nama_produk


def atur_ulang():
    st.session_state['f_periode'] = 'Seluruh periode'
    st.session_state['f_kat'] = []
    st.session_state['f_lok'] = []
    st.session_state['f_sku'] = []
    st.session_state.pop('f_dari', None)
    st.session_state.pop('f_sampai', None)


def hitung_rentang(pilihan):
    akhir_ = pd.Timestamp(tgl_maks)
    if pilihan == '30 hari terakhir':
        return akhir_ - pd.Timedelta(days=29), akhir_
    if pilihan == '90 hari terakhir':
        return akhir_ - pd.Timedelta(days=89), akhir_
    if pilihan == '6 bulan terakhir':
        return akhir_ - pd.DateOffset(months=6) + pd.Timedelta(days=1), akhir_
    if pilihan.startswith('Tahun '):
        th = int(pilihan.split()[1])
        return pd.Timestamp(th, 1, 1), pd.Timestamp(th, 12, 31)
    return pd.Timestamp(tgl_min), akhir_


st.sidebar.markdown('<p class="judul-filter">Filter</p>', unsafe_allow_html=True)
periode = st.sidebar.selectbox('Periode', PRESET, key='f_periode')
if periode == 'Pilih sendiri':
    c1, c2 = st.sidebar.columns(2)
    dari = c1.date_input('Dari', value=tgl_min, min_value=tgl_min, max_value=tgl_maks, key='f_dari')
    sampai = c2.date_input('Sampai', value=tgl_maks, min_value=tgl_min, max_value=tgl_maks, key='f_sampai')
    if dari > sampai:
        st.sidebar.warning('Tanggal awal lebih akhir dari tanggal akhir. Keduanya ditukar.')
        dari, sampai = sampai, dari
    awal, akhir = pd.Timestamp(dari), pd.Timestamp(sampai)
else:
    awal, akhir = hitung_rentang(periode)
    awal = max(awal, pd.Timestamp(tgl_min))
    akhir = min(akhir, pd.Timestamp(tgl_maks))

kategori_semua = sorted(harian.kategori_produk.dropna().unique())
lokasi_semua = sorted(sku_lokasi.dropna().unique())
kategori = st.sidebar.multiselect('Kategori produk', kategori_semua, key='f_kat', placeholder='Semua kategori')
lokasi = st.sidebar.multiselect('Lokasi simpan', lokasi_semua, key='f_lok', placeholder='Semua lokasi')

# Daftar produk menyempit mengikuti kategori dan lokasi. Pilihan lama yang sudah tidak ada di daftar dibuang
# lebih dulu, kalau tidak Streamlit akan menolaknya.
opsi_sku = [s for s in sorted(harian.sku.unique())
            if (not kategori or sku_kategori.get(s) in kategori) and (not lokasi or sku_lokasi.get(s) in lokasi)]
st.session_state['f_sku'] = [s for s in st.session_state.get('f_sku', []) if s in opsi_sku]
sku_terpilih = st.sidebar.multiselect('Produk tertentu', opsi_sku, key='f_sku', placeholder='Semua produk',
                                      format_func=lambda s: f'{sku_nama.get(s, s)} · {s}')

sku_aktif = sku_terpilih or opsi_sku

saring = harian.tanggal.between(awal, akhir) & harian.sku.isin(sku_aktif)
f = harian[saring].sort_values(['tanggal', 'sku'])

# Ringkasan filter yang sedang berlaku, selalu terlihat di sidebar.
sidebar_ringkas = (f'<div class="ringkas"><b>{f.sku.nunique()}</b> dari {harian.sku.nunique()} produk<br>'
                   f'<b>{f.tanggal.nunique()}</b> hari<br><span>{awal:%d %b %Y} sampai {akhir:%d %b %Y}</span></div>')
st.sidebar.markdown(sidebar_ringkas, unsafe_allow_html=True)
dipakai = periode != 'Seluruh periode' or bool(kategori or lokasi or sku_terpilih)
st.sidebar.button('Atur ulang filter', on_click=atur_ulang, disabled=not dipakai, use_container_width=True)
st.sidebar.caption(f'Data tersedia {tgl_min:%d %b %Y} sampai {tgl_maks:%d %b %Y}.')

if f.empty:
    st.warning('Tidak ada data untuk kombinasi filter ini. Biasanya karena kategori dan lokasi yang dipilih '
               'tidak punya produk bersama.')
    st.button('Atur ulang filter', on_click=atur_ulang, key='reset_utama')
    st.stop()

# Cuaca dan kalender per hari, dengan angka penjualannya dihitung dari baris yang sudah disaring,
# jadi tab cuaca ikut berubah mengikuti kategori, lokasi, produk, dan periode.
_hari = (f.groupby('tanggal', as_index=False)
         .agg(total_masuk=('produksi', 'sum'), total_terjual=('terjual', 'sum'), total_ditarik=('jumlah_ditarik', 'sum'),
              total_penjualan_pelanggan=('penjualan_pelanggan', 'sum'), total_stok_akhir=('stok_akhir_sistem', 'sum')))
cuaca_f = _hari.merge(cuaca_harian[['tanggal'] + list(_sama)], on='tanggal', how='left')
# Hari toko tutup (seluruh produk tanpa produksi dan tanpa penjualan, yaitu Idulfitri dan Iduladha)
# ditentukan dari seluruh toko, bukan dari produk yang sedang difilter. Hari itu dikeluarkan dari
# perbandingan per hari, karena penjualan nol saat tutup bukan pengaruh cuaca atau hari libur, dan
# kalau ikut dirata-rata, angka libur nasional dan akhir pekan tertarik turun.
_toko = harian.groupby('tanggal')[['produksi', 'penjualan_pelanggan']].sum()
hari_tutup = set(_toko.index[(_toko.produksi == 0) & (_toko.penjualan_pelanggan == 0)])
cuaca_f = cuaca_f[~cuaca_f.tanggal.isin(hari_tutup)]
jml_tutup = int(f.tanggal.isin(hari_tutup).groupby(f.tanggal).first().sum())

# ----------------------------------------------------------------------------- judul dan KPI
def chip(ikon, label, nilai, nada='netral'):
    return (f'<span class="chip chip-{nada}"><b>{ikon}</b>'
            f'<span class="chip-label">{label}</span><span class="chip-nilai">{nilai}</span></span>')


terpilih_global = evaluasi[evaluasi.dipilih] if not evaluasi.empty else evaluasi
if not terpilih_global.empty:
    tg = terpilih_global.iloc[0]
    chip_model = chip('◆', 'Model terpilih',
                      f'{tg.nama_model} {str(tg.varian_fitur).replace("_", " ")} · WAPE {float(tg.wape):.1%}')
else:
    chip_model = chip('◆', 'Model', 'belum dilatih', 'waspada')
if not muatan.empty and str(muatan.status.iloc[0]) == 'SUKSES':
    chip_muatan = chip('✓', 'Muatan terakhir', f'{pd.to_datetime(muatan.waktu_mulai.iloc[0]):%d %b %Y %H:%M}', 'baik')
else:
    chip_muatan = chip('!', 'Muatan terakhir', 'perlu diperiksa', 'kritis')

# Pemisah ribuan hanya diterapkan pada angkanya. Mengganti seluruh koma pada potongan HTML akan
# ikut merusak tanda baca kalimat dan koma pada awalan data:image/png;base64, sehingga gambar gagal muncul.
jml_catatan = f'{len(f):,}'.replace(',', '.')
st.markdown(
    f'<div class="hero">'
    f'  <div class="hero-kiri">'
    f'    <span class="mata">Production Wise · Toko kue Banjarbaru</span>'
    f'    <h1>Berapa yang harus<br><em>diproduksi besok?</em></h1>'
    f'    <p class="hero-sub">Pantau produksi, penjualan, dan penarikan, lalu susun rencana produksi '
    f'       dengan bantuan model prediksi.</p>'
    f'    <div class="chips">'
    f'      {chip("▦", "Data", f"{tgl_min:%d %b %Y} – {tgl_maks:%d %b %Y}")}'
    f'      {chip_muatan}{chip_model}'
    f'    </div>'
    f'  </div>'
    f'  <div class="hero-kanan"><img src="{aset("hero")}" alt=""></div>'
    f'</div>', unsafe_allow_html=True)

# Tabel per produk dihitung dari baris yang sudah disaring, sehingga ikut berubah dengan rentang tanggal.
# Sebelumnya tabel ini diambil dari view seluruh periode dan tidak mengikuti filter tanggal.
per_produk_f = (f.groupby(['sku', 'nama_produk', 'kategori_produk'], as_index=False)
                .agg(hari_tercatat=('tanggal', 'nunique'), total_produksi=('produksi', 'sum'),
                     total_terjual=('terjual', 'sum'), total_penjualan_pelanggan=('penjualan_pelanggan', 'sum'),
                     total_ditarik=('jumlah_ditarik', 'sum'), jumlah_hari_habis=('flag_habis', 'sum'),
                     stok_awal_pertama=('stok_awal', 'first')))
# Definisi mengikuti laporan Visualisasi Data: persen ditarik = ditarik / produksi, dan sering habis =
# habis pada minimal 15% hari buka. Hari buka = hari tercatat dikurangi hari toko tutup.
_buka = (f[~f.tanggal.isin(hari_tutup)].groupby('sku').tanggal.nunique())
per_produk_f['hari_buka'] = per_produk_f.sku.map(_buka).fillna(0).astype(int)
per_produk_f['persen_ditarik'] = (per_produk_f.total_ditarik / per_produk_f.total_produksi.where(per_produk_f.total_produksi > 0)
                                  * 100).fillna(0)
per_produk_f['persen_hari_habis'] = (per_produk_f.jumlah_hari_habis / per_produk_f.hari_buka.where(per_produk_f.hari_buka > 0)
                                     * 100).fillna(0)
_peny = per_produk_f.stok_awal_pertama + per_produk_f.total_produksi
per_produk_f['sell_through'] = (per_produk_f.total_penjualan_pelanggan / _peny.where(_peny > 0)).fillna(0)
per_produk_f['nilai_ditarik'] = per_produk_f.total_ditarik * per_produk_f.sku.map(harga)
_lebih = per_produk_f.persen_ditarik >= 10
_habis = per_produk_f.persen_hari_habis >= 15
per_produk_f['status_produksi'] = np.select(
    [_lebih & _habis, _lebih, _habis],
    ['kelebihan dan sering habis', 'cenderung kelebihan', 'cenderung kurang'], 'cukup pas')

total_produksi = int(f.produksi.sum())
total_jual = int(f.penjualan_pelanggan.sum())
total_tarik = int(f.jumlah_ditarik.sum())
persen_tarik = total_tarik / total_produksi if total_produksi else 0   # ditarik / produksi, sama dengan Visdat
# Stok awal hanya dihitung sekali per SKU, yaitu pada hari pertama periode. Menjumlahkan stok awal
# setiap hari akan menghitung barang yang sama berkali-kali dan membuat sell-through terlihat kecil.
stok_awal_periode = f.sort_values('tanggal').groupby('sku').stok_awal.first().sum()
penyebut = stok_awal_periode + total_produksi
sell_through = total_jual / penyebut if penyebut else 0
hari_habis = int(f.flag_habis.sum())
nilai_hilang = float((f.jumlah_ditarik * f.sku.map(harga)).sum())

rb = lambda v: f'{v:,.0f}'.replace(',', '.')
k = st.columns(4)
kartu_kpi(k[0], 'Penjualan pelanggan', rb(total_jual), 'unit sampai ke tangan pembeli',
          'kpi_penjualan', C_BIRU)
kartu_kpi(k[1], 'Produk ditarik', f'{persen_tarik:.1%}',
          f'{rb(total_tarik)} unit, setara {rupiah(nilai_hilang)}', 'kpi_nilai', C_ORANYE)
kartu_kpi(k[2], 'Kejadian stok habis', rb(hari_habis), 'permintaan yang tidak terlayani',
          'kpi_habis', C_AQUA)
kartu_kpi(k[3], 'Produksi masuk', rb(total_produksi),
          f'sell-through {sell_through:.1%}', 'kpi_produksi', C_KUNING)

st.caption('Nilai produk ditarik dihitung pada harga jual, jadi angkanya adalah potensi pendapatan yang hilang.')

st.write('')

tab1, tab2, tab3, tab4, tab6, tab5 = st.tabs(
    ['Produksi', 'Penarikan', 'Cuaca dan kalender', 'Prediksi', 'Simulasi', 'Kualitas data'])

# ----------------------------------------------------------------------------- tab 1
with tab1:
    kepala_tab('pembatas', 'Produksi dan penjualan', 'Berapa yang dibuat, berapa yang laku, dan selisihnya dari hari ke hari.')
    st.subheader('Tren harian')
    agg = f.groupby('tanggal', as_index=False).agg(produksi=('produksi', 'sum'),
                                                   penjualan=('penjualan_pelanggan', 'sum'),
                                                   ditarik=('jumlah_ditarik', 'sum'))
    # Garis harian 669 titik terlalu riuh untuk dibaca, jadi dipakai sebagai latar samar dan
    # rata-rata bergerak 7 hari yang menjadi garis utamanya.
    fig = go.Figure()
    for nama, kolom, warna in (('Produksi masuk', 'produksi', C_ORANYE), ('Penjualan pelanggan', 'penjualan', C_BIRU),
                               ('Ditarik', 'ditarik', C_AQUA)):
        fig.add_trace(go.Scatter(x=agg.tanggal, y=agg[kolom], mode='lines', showlegend=False,
                                 line=dict(color=warna, width=1), opacity=0.22, hoverinfo='skip'))
        fig.add_trace(go.Scatter(x=agg.tanggal, y=agg[kolom].rolling(7, min_periods=1).mean(), name=nama,
                                 mode='lines', line=dict(color=warna, width=2.6, shape='spline'),
                                 hovertemplate='%{y:.0f} unit<extra>' + nama + '</extra>'))
    fig.update_layout(hovermode='x unified')
    st.plotly_chart(tata_letak(fig, 360, 'unit per hari'), use_container_width=True)
    st.caption('Garis tebal adalah rata-rata bergerak 7 hari, garis samar di belakangnya angka harian.')
    tabel_data(agg, 'tren harian')

    kiri, kanan = st.columns(2)
    with kiri:
        st.subheader('Penjualan per kategori')
        kat = f.groupby('kategori_produk', as_index=False).penjualan_pelanggan.sum().sort_values('penjualan_pelanggan')
        fig = batang_h(kat.kategori_produk, kat.penjualan_pelanggan,
                       teks=kat.penjualan_pelanggan.map(lambda v: f'{v:,.0f}'.replace(',', '.')),
                       hover='%{y}: %{x:.0f} unit<extra></extra>', tinggi=360, judul_x='unit terjual ke pelanggan')
        st.plotly_chart(fig, use_container_width=True)
        tabel_data(kat.sort_values('penjualan_pelanggan', ascending=False), 'penjualan per kategori')
    with kanan:
        st.subheader('Kelebihan produksi per kategori dan hari')
        # Persen dari produksi: berapa bagian produksi yang tidak terjual ke pelanggan. Dihitung dari
        # jumlah, bukan rata-rata per SKU, supaya kategori bervolume besar tidak tertutup yang kecil.
        # Hari toko tutup tidak dihitung karena produksi dan penjualannya sama-sama nol.
        urut = ['Senin', 'Selasa', 'Rabu', 'Kamis', 'Jumat', 'Sabtu', 'Minggu']
        hk = (f[~f.tanggal.isin(hari_tutup)]
              .groupby(['kategori_produk', 'nama_hari'], as_index=False)
              .agg(produksi=('produksi', 'sum'), penjualan=('penjualan_pelanggan', 'sum')))
        hk['lebih_pct'] = (hk.produksi - hk.penjualan) / hk.produksi.where(hk.produksi > 0) * 100
        peta = hk.pivot(index='kategori_produk', columns='nama_hari', values='lebih_pct')
        peta = peta[[h for h in urut if h in peta.columns]]
        peta = peta.loc[peta.mean(axis=1).sort_values().index]
        # Skala warna dipotong di persentil 90 supaya satu sel ekstrem (kategori yang diproduksi
        # per angkatan, misalnya kue kering) tidak membuat sel lain tampak sama pucat. Angka di sel tetap asli.
        nilai = np.abs(peta.to_numpy()[~np.isnan(peta.to_numpy())])
        batas = max(float(np.percentile(nilai, 90)), 10.0) if nilai.size else 10.0
        teks_sel = peta.map(lambda v: '' if pd.isna(v) else f'{int(round(v)) + 0}%')
        fig = go.Figure(go.Heatmap(
            z=peta.to_numpy(), x=peta.columns, y=peta.index, zmid=0, zmin=-batas, zmax=batas,
            colorscale=[[0, C_AQUA], [0.5, '#2E2422'], [1, C_BIRU]], xgap=3, ygap=3,
            text=teks_sel.to_numpy(), texttemplate='%{text}', textfont=dict(color=TEKS, size=12),
            colorbar=dict(title=dict(text='% dari produksi', font=dict(color=TEKS_2, size=11)),
                          tickfont=dict(color=TEKS_2), thickness=10, outlinewidth=0, ticksuffix='%'),
            hovertemplate='%{y}, %{x}<br>%{z:.1f}% produksi tidak terjual<extra></extra>'))
        fig = tata_letak(fig, 360)
        fig.update_yaxes(gridcolor='rgba(0,0,0,0)')
        fig.update_xaxes(tickangle=0, side='top', linecolor='rgba(0,0,0,0)',
                         tickvals=list(peta.columns), ticktext=[h[:3] for h in peta.columns])
        st.plotly_chart(fig, use_container_width=True)
        st.caption('Makin merah, makin besar bagian produksi yang tidak terjual pada hari itu. '
                   'Hijau berarti penjualan melebihi produksi hari itu, dipenuhi dari stok sebelumnya.')
        tabel_data(hk.assign(lebih_pct=hk.lebih_pct.round(1)), 'kelebihan produksi per kategori dan hari')

    st.subheader('Tren mingguan sell-through')
    mg = mingguan[mingguan.sku.isin(sku_aktif)]
    mg = mg[pd.to_datetime(mg.tanggal_awal).between(awal, akhir)]
    if not mg.empty:
        mgs = mg.groupby('tanggal_awal', as_index=False).agg(jual=('total_penjualan_pelanggan', 'sum'),
                                                             masuk=('total_masuk', 'sum'),
                                                             awal_stok=('stok_awal_minggu', 'sum'))
        mgs['sell_through'] = mgs.jual / (mgs.awal_stok + mgs.masuk)
        fig = go.Figure(go.Scatter(x=pd.to_datetime(mgs.tanggal_awal), y=mgs.sell_through, mode='lines',
                                   line=dict(color=C_BIRU, width=2),
                                   hovertemplate='%{x|%d %b %Y}: %{y:.1%}<extra></extra>'))
        fig.update_yaxes(tickformat='.0%')
        st.plotly_chart(tata_letak(fig, 300, 'sell-through mingguan'), use_container_width=True)
        tabel_data(mgs, 'sell-through mingguan')

# ----------------------------------------------------------------------------- tab 2
with tab2:
    kepala_tab('kpi_habis', 'Penarikan dan kehabisan', 'Di produk mana pemborosan terjadi, dan mana yang justru sering habis.')
    st.subheader('Produk penyumbang penarikan terbesar')
    pp = per_produk_f.copy()
    top = pp.nlargest(12, 'total_ditarik').sort_values('total_ditarik')
    fig = batang_h(top.nama_produk, top.total_ditarik, customdata=top[['persen_ditarik']],
                   hover='%{y}<br>%{x:.0f} unit ditarik<br>%{customdata[0]:.1f}% dari produksi<extra></extra>',
                   tinggi=420, judul_x='unit ditarik pada periode terpilih')
    st.plotly_chart(fig, use_container_width=True)
    tabel_data(pp.nlargest(20, 'total_ditarik')[['sku', 'nama_produk', 'kategori_produk', 'total_produksi',
                                                 'total_penjualan_pelanggan', 'total_ditarik', 'persen_ditarik',
                                                 'sell_through', 'status_produksi', 'nilai_ditarik']],
               '20 produk penarikan terbesar')

    kiri, kanan = st.columns(2)
    with kiri:
        st.subheader('Nilai penarikan per kategori')
        nk = (pp.groupby('kategori_produk', as_index=False).nilai_ditarik.sum().sort_values('nilai_ditarik'))
        fig = batang_h(nk.kategori_produk, nk.nilai_ditarik, warna=C_ORANYE,
                       hover='%{y}: Rp %{x:,.0f}<extra></extra>', tinggi=340, judul_x='rupiah produk ditarik')
        st.plotly_chart(fig, use_container_width=True)
        tabel_data(nk.sort_values('nilai_ditarik', ascending=False), 'nilai penarikan per kategori')
    with kanan:
        st.subheader('Status produksi per produk')
        hit = pp.status_produksi.value_counts().reset_index()
        hit.columns = ['status_produksi', 'jumlah_produk']
        fig = batang_h(hit.status_produksi, hit.jumlah_produk, teks=hit.jumlah_produk,
                       hover='%{y}: %{x} produk<extra></extra>', tinggi=340, judul_x='jumlah produk')
        st.plotly_chart(fig, use_container_width=True)
        st.caption('Cenderung kelebihan: unit ditarik minimal 10% dari produksi. Cenderung kurang: habis '
                   'pada minimal 15% hari buka. Kelebihan dan sering habis: memenuhi keduanya, artinya '
                   'produksinya tidak stabil. Selain itu cukup pas.')
        tabel_data(hit, 'status produksi')

    st.subheader('Produk berisiko kedaluwarsa')
    st.caption('Berdasarkan kondisi stok pada hari data terakhir, jadi tidak mengikuti filter periode.')
    rk = risiko[risiko.sku.isin(sku_aktif)].copy()
    berisiko = int(rk.berisiko_kedaluwarsa.sum()) if 'berisiko_kedaluwarsa' in rk else 0
    if berisiko:
        st.markdown(f'<span style="color:{ST_KRITIS}">⚠ <b>{berisiko} produk</b> ditandai berisiko kedaluwarsa '
                    f'pada kondisi stok terakhir.</span>', unsafe_allow_html=True)
    else:
        st.markdown(f'<span style="color:{ST_BAIK}">✓ Tidak ada produk bertanda risiko kedaluwarsa pada '
                    f'kondisi stok terakhir.</span>', unsafe_allow_html=True)
    st.dataframe(rk.sort_values('berisiko_kedaluwarsa', ascending=False), use_container_width=True, hide_index=True)

# ----------------------------------------------------------------------------- tab 3
with tab3:
    kepala_tab('tab_cuaca', 'Cuaca dan kalender', 'Seberapa besar hujan, akhir pekan, dan hari besar menggerakkan penjualan.')
    ck = cuaca_f.copy()
    st.subheader('Penjualan harian menurut kondisi cuaca')
    kc = ck.groupby('kondisi_cuaca', as_index=False).agg(rata_penjualan=('total_penjualan_pelanggan', 'mean'),
                                                         jumlah_hari=('tanggal', 'count')).sort_values('rata_penjualan')
    fig = batang_h(kc.kondisi_cuaca, kc.rata_penjualan, customdata=kc[['jumlah_hari']],
                   teks=kc.rata_penjualan.map(lambda v: f'{v:,.0f}'.replace(',', '.')),
                   hover='%{y}<br>%{x:.0f} unit per hari<br>%{customdata[0]} hari<extra></extra>',
                   tinggi=300, judul_x='rata-rata penjualan pelanggan per hari')
    st.plotly_chart(fig, use_container_width=True)
    tabel_data(kc.sort_values('rata_penjualan', ascending=False), 'penjualan per kondisi cuaca')

    st.subheader('Pengaruh hari khusus')
    kol = st.columns(4)
    dasar = ck[~(ck.is_libur_nasional.fillna(False) | ck.is_cuti_bersama.fillna(False)
                 | ck.is_weekend.fillna(False) | ck.is_ramadhan.fillna(False))]
    acuan = dasar.total_penjualan_pelanggan.mean() if not dasar.empty else float('nan')
    kol[0].metric('Hari biasa', f'{acuan:,.0f}'.replace(',', '.'), help='Bukan akhir pekan, libur nasional, cuti bersama, atau Ramadan')
    for i, (label, kolom) in enumerate((('Akhir pekan', 'is_weekend'), ('Libur nasional', 'is_libur_nasional'),
                                        ('Ramadan', 'is_ramadhan')), start=1):
        bagian = ck[ck[kolom].fillna(False)]
        if bagian.empty or pd.isna(acuan):
            kol[i].metric(label, 'tidak ada data')
        else:
            rata = bagian.total_penjualan_pelanggan.mean()
            kol[i].metric(label, f'{rata:,.0f}'.replace(',', '.'), f'{(rata / acuan - 1):+.1%} vs hari biasa')
    st.caption('Angka adalah rata-rata penjualan pelanggan per hari, menjumlahkan seluruh produk dan seluruh '
               'satuan (pcs, box, slice, kg, cup, buah, toples).')

    st.subheader('Kenaikan penjualan per hari libur')
    kal = cuaca_harian[cuaca_harian.tanggal.between(awal, akhir)]
    peristiwa = peristiwa_kalender(ck, kal)
    if peristiwa.empty:
        st.info('Tidak ada hari libur, cuti bersama, Ramadan, atau libur sekolah pada periode terpilih.')
    else:
        pv = peristiwa.sort_values('mulai', ascending=False)
        ada = pv.perubahan.notna()
        warna = np.where(pv.perubahan >= 0, C_AQUA, C_BIRU)
        teks = [('toko tutup' if not a else f'{v:+.0%}') for a, v in zip(ada, pv.perubahan)]
        fig = go.Figure(go.Bar(
            x=pv.perubahan.fillna(0), y=pv.label, orientation='h', marker_color=warna,
            text=teks, textposition='outside', textfont_color=TEKS_2, cliponaxis=False,
            customdata=pv[['rentang', 'hari_buka', 'rata_aktual', 'rata_acuan']],
            hovertemplate=('<b>%{y}</b><br>%{customdata[0]}<br>%{customdata[1]} hari buka'
                           '<br>rata-rata %{customdata[2]:,.0f} unit per hari'
                           '<br>acuan hari biasa %{customdata[3]:,.0f} unit<br>perubahan %{x:+.1%}<extra></extra>')))
        jangkau = float(np.nanmax(np.abs(pv.perubahan))) if ada.any() else 0.1
        fig.update_xaxes(range=[-jangkau * 1.35, jangkau * 1.35], tickformat='+.0%', zeroline=True,
                         zerolinecolor='#6B524D', zerolinewidth=1)
        fig = tata_letak(fig, max(320, 26 * len(pv) + 60), judul_x='perubahan penjualan dibanding hari biasa')
        fig.update_layout(bargap=0.35, margin=dict(l=10, r=40, t=20, b=10))
        fig.update_yaxes(gridcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig, use_container_width=True)
        st.caption('Acuan setiap tanggal adalah rata-rata penjualan pada hari yang sama dalam pekan-pekan '
                   'sekitarnya (enam pekan sebelum dan sesudah) yang bukan hari libur, cuti bersama, Ramadan, '
                   'atau libur sekolah. Cuti bersama digabung ke hari libur terdekat.')
        tabel_data(peristiwa.drop(columns=['mulai']).assign(perubahan=(peristiwa.perubahan * 100).round(1))
                   .rename(columns={'perubahan': 'perubahan_pct'}), 'kenaikan penjualan per hari libur')

    st.subheader('Curah hujan dan penjualan harian')
    fig = go.Figure(go.Scatter(x=ck.precip, y=ck.total_penjualan_pelanggan, mode='markers',
                               marker=dict(color=C_BIRU, size=8, opacity=0.55,
                                           line=dict(color=KARTU, width=2)),
                               customdata=ck[['tanggal']].astype(str),
                               hovertemplate='%{customdata[0]}<br>hujan %{x:.1f} mm<br>%{y:.0f} unit<extra></extra>'))
    st.plotly_chart(tata_letak(fig, 330, 'penjualan pelanggan per hari', 'curah hujan harian (mm)'),
                    use_container_width=True)
    korelasi = ck[['precip', 'total_penjualan_pelanggan']].corr().iloc[0, 1]
    arah = 'menurun' if korelasi < 0 else 'naik'
    st.caption(f'Korelasi Pearson curah hujan dengan penjualan harian pada periode terpilih: {korelasi:.3f}. '
               f'Tanda {"negatif" if korelasi < 0 else "positif"} berarti penjualan cenderung {arah} saat hujan '
               'makin deras. Nilai mendekati nol berarti hubungannya lemah.')
    if jml_tutup:
        st.caption(f'{jml_tutup} hari toko tutup (Idulfitri dan Iduladha) tidak dihitung pada seluruh '
                   'perbandingan di tab ini, karena penjualan nol saat tutup bukan pengaruh cuaca atau kalender.')
    tabel_data(ck[['tanggal', 'nama_hari', 'kondisi_cuaca', 'precip', 'tempmax', 'humidity',
                   'total_penjualan_pelanggan', 'total_ditarik']], 'cuaca dan penjualan harian')

# ----------------------------------------------------------------------------- tab 4
with tab4:
    kepala_tab('tab_libur', 'Prediksi penjualan', 'Seberapa dekat model dengan kenyataan, dan model mana yang dipakai.')
    if evaluasi.empty:
        st.info('Tabel evaluasi model masih kosong. Jalankan Run_ML.ps1 lebih dulu.')
    else:
        utama = evaluasi[~evaluasi.nama_model.str.contains('musiman')].sort_values('wape')
        terpilih = evaluasi[evaluasi.dipilih]
        st.subheader('Model yang dipakai')
        if not terpilih.empty:
            t = terpilih.iloc[0]
            # Nama model ditulis sebagai kalimat, bukan dijejalkan ke kartu metrik yang sempit.
            st.markdown(f'<p class="sorot">Model terpilih <b>{t.nama_model.upper()}</b> '
                        f'{str(t.varian_fitur).replace("_", " ")}</p>', unsafe_allow_html=True)
            m = st.columns(4)
            m[0].metric('WAPE', f'{float(t.wape):.2%}', help='Galat absolut dibagi total penjualan, makin kecil makin baik')
            m[1].metric('MAE', f'{float(t.mae):.2f} unit')
            m[2].metric('RMSE', f'{float(t.rmse):.2f} unit')
            m[3].metric('R squared', f'{float(t.r2):.3f}')
            dasar = utama[utama.varian_fitur == 'baseline'].wape.min()
            if pd.notna(dasar):
                st.caption(f'Baseline terbaik ber-WAPE {dasar:.2%}, jadi model terpilih memperbaiki '
                           f'{(dasar - float(t.wape)) * 100:.1f} poin persen.')

        st.subheader('Perbandingan model')
        pb = utama.sort_values('wape', ascending=False)
        fig = batang_h(pb.nama_model + ' · ' + pb.varian_fitur, pb.wape * 100,
                       warna=[C_BIRU if d else C_ORANYE for d in pb.dipilih],
                       teks=[f'{v:.1f}%' for v in pb.wape * 100],
                       hover='%{y}<br>WAPE %{x:.2f}%<extra></extra>', tinggi=300,
                       judul_x='WAPE (%), makin kecil makin baik')
        st.plotly_chart(fig, use_container_width=True)
        st.caption('Batang merah muda adalah model terpilih, oranye adalah pembanding.')
        tabel_data(evaluasi, 'seluruh hasil evaluasi model termasuk uji musiman')

        daftar_model = sorted(ambil('SELECT DISTINCT nama_model FROM mart.v_prediksi_vs_aktual').nama_model)
        # Default mengikuti model yang terpilih di tabel evaluasi, bukan nama yang ditulis tetap.
        nama_terpilih = (f'{terpilih.iloc[0].nama_model}_{terpilih.iloc[0].varian_fitur}'
                         if not terpilih.empty else '')
        bawaan = nama_terpilih if nama_terpilih in daftar_model else daftar_model[0]
        rapi = lambda n: n.replace('_', ' ').replace('xgboost', 'XGBoost').replace('ma7', 'MA7').capitalize()
        pilih = st.selectbox('Model yang ditampilkan', daftar_model, index=daftar_model.index(bawaan),
                             format_func=rapi)
        pred = ambil(f"SELECT * FROM mart.v_prediksi_vs_aktual WHERE nama_model = '{pilih}'")
        pred = pred[pred.sku.isin(sku_aktif)]

        if pred.empty:
            st.warning('Tidak ada prediksi untuk filter ini.')
        else:
            st.caption(f'Periode uji model ini {pred.tanggal.min():%d %b %Y} sampai {pred.tanggal.max():%d %b %Y}. '
                       'Periode uji tidak mengikuti filter tanggal karena ditetapkan saat pelatihan model.')
            st.subheader('Aktual dan prediksi, total seluruh produk per hari')
            ap = pred.groupby('tanggal', as_index=False).agg(aktual=('aktual', 'sum'), prediksi=('prediksi', 'sum'))
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=ap.tanggal, y=ap.aktual, name='Aktual', mode='lines',
                                     line=dict(color=C_BIRU, width=2), hovertemplate='%{y:.0f} unit<extra>Aktual</extra>'))
            fig.add_trace(go.Scatter(x=ap.tanggal, y=ap.prediksi, name='Prediksi', mode='lines',
                                     line=dict(color=C_ORANYE, width=2), hovertemplate='%{y:.0f} unit<extra>Prediksi</extra>'))
            fig.update_layout(hovermode='x unified')
            st.plotly_chart(tata_letak(fig, 360, 'unit per hari'), use_container_width=True)
            galat_total = (ap.aktual - ap.prediksi).abs().sum() / ap.aktual.sum()
            st.caption(f'Pada tingkat total harian, galatnya {galat_total:.2%} dari penjualan. Angka ini lebih kecil '
                       'daripada WAPE per SKU karena kelebihan satu produk saling menutup dengan kekurangan produk lain.')
            tabel_data(ap, 'aktual dan prediksi harian')

            kiri, kanan = st.columns(2)
            with kiri:
                st.subheader('Aktual dan prediksi per SKU-hari')
                contoh = pred.sample(min(3000, len(pred)), random_state=42)
                batas = float(max(contoh.aktual.max(), contoh.prediksi.max()))
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=contoh.aktual, y=contoh.prediksi, mode='markers', name='SKU-hari',
                                         marker=dict(color=C_BIRU, size=8, opacity=0.35,
                                                     line=dict(color=KARTU, width=1)),
                                         customdata=contoh[['nama_produk']],
                                         hovertemplate='%{customdata[0]}<br>aktual %{x:.0f}, prediksi %{y:.1f}<extra></extra>'))
                fig.add_trace(go.Scatter(x=[0, batas], y=[0, batas], mode='lines', name='Prediksi sama dengan aktual',
                                         line=dict(color=TEKS_2, width=1, dash='dot'), hoverinfo='skip'))
                st.plotly_chart(tata_letak(fig, 360, 'prediksi', 'aktual'), use_container_width=True)
            with kanan:
                st.subheader('Galat per kategori')
                gk = pred.groupby('kategori_produk', as_index=False).agg(aktual=('aktual', 'sum'),
                                                                         galat=('galat_absolut', 'sum'))
                gk['wape'] = gk.galat / gk.aktual.where(gk.aktual > 0)
                gk = gk.dropna(subset=['wape']).sort_values('wape')
                fig = batang_h(gk.kategori_produk, gk.wape * 100, teks=[f'{v:.1f}%' for v in gk.wape * 100],
                               hover='%{y}: WAPE %{x:.1f}%<extra></extra>', tinggi=360, judul_x='WAPE (%)')
                st.plotly_chart(fig, use_container_width=True)
                tabel_data(gk.sort_values('wape', ascending=False), 'galat per kategori')

            st.subheader('Produk dengan galat terbesar')
            gs = pred.groupby(['sku', 'nama_produk'], as_index=False).agg(
                aktual=('aktual', 'sum'), galat=('galat_absolut', 'sum'))
            gs['mae'] = gs.galat / pred.groupby(['sku', 'nama_produk']).size().values
            gs['wape'] = gs.galat / gs.aktual.where(gs.aktual > 0)
            st.dataframe(gs.sort_values('galat', ascending=False).head(15), use_container_width=True, hide_index=True)
            st.caption('WAPE dikosongkan untuk produk yang tidak terjual sama sekali pada periode uji, '
                       'karena pembaginya nol.')

# ----------------------------------------------------------------------------- tab simulasi
@st.cache_data(ttl=1800, show_spinner='Menyiapkan data untuk simulasi...')
def data_mentah():
    return mp.load_dataset(get_engine())


@st.cache_resource
def model_simulasi(varian: str):
    fitur = mp.FEATURES_NO_EXT if varian == 'tanpa_eksternal' else mp.FEATURES_EXT
    return sim.muat_model(DIR_MODEL / f'xgb_{varian}.json', fitur), fitur


@st.cache_data(ttl=6 * 3600, show_spinner=False)
def cuaca_open_meteo(tanggal: str):
    """Cuaca harian Banjarbaru dari Open-Meteo untuk tanggal yang belum ada di DWH.

    Lokasi dan variabelnya sama dengan yang dipakai pipeline. Arsip dicoba lebih dulu (cuaca yang sudah
    terjadi), lalu ramalan (tanggal yang belum terjadi). Kalau keduanya gagal atau kosong, hasilnya None
    dan isian memakai rata-rata bulanan.
    """
    import json
    import urllib.parse
    import urllib.request
    harian = ['temperature_2m_max', 'temperature_2m_min', 'relative_humidity_2m_mean',
              'precipitation_sum', 'precipitation_hours']
    kueri = urllib.parse.urlencode({'latitude': -3.4459, 'longitude': 114.81, 'start_date': tanggal,
                                    'end_date': tanggal, 'daily': ','.join(harian), 'timezone': 'Asia/Makassar'})
    for alamat in ('https://archive-api.open-meteo.com/v1/archive', 'https://api.open-meteo.com/v1/forecast'):
        try:
            with urllib.request.urlopen(f'{alamat}?{kueri}', timeout=8) as jawab:
                d = json.load(jawab).get('daily', {})
            nilai = [d.get(k, [None])[0] for k in harian]
            if all(v is not None for v in nilai):
                sumber = 'arsip' if 'archive' in alamat else 'ramalan'
                return dict(zip(['tempmax', 'tempmin', 'humidity', 'precip', 'precip_hours'], map(float, nilai)),
                            sumber=sumber)
        except Exception:
            continue
    return None


def isi_keadaan(prefix: str, tgl: pd.Timestamp, tgl_akhir_data: pd.Timestamp, pakai_eksternal: bool):
    """Tampilkan isian cuaca dan kalender untuk satu tanggal, terisi otomatis.

    Tanggal di dalam periode data: nilainya diambil dari DWH dan dikunci, karena model memakai catatan itu.
    Tanggal sesudah data terakhir: kalender di DWH belum mencakupnya, jadi hari libur diisi tidak, dan cuaca
    diisi rata-rata bulan yang sama pada tahun-tahun sebelumnya. Keduanya bisa diubah.
    Kunci widget memuat tanggal, supaya isian ikut berganti saat tanggal diganti.
    """
    tercatat = tgl <= tgl_akhir_data
    baris = cuaca_harian[cuaca_harian.tanggal == tgl]
    bulan = cuaca_harian[cuaca_harian.tanggal.dt.month == tgl.month]
    if tercatat and not baris.empty:
        r = baris.iloc[0]
        ya = lambda v: bool(v) if pd.notna(v) else False
        awal_isi = dict(libur=ya(r.is_libur_nasional), cuti=ya(r.is_cuti_bersama), ramadhan=ya(r.is_ramadhan),
                        suhu=float(np.clip(r.tempmax, 15, 45)), hujan=float(np.clip(r.precip, 0, 200)))
        dasar = dict(tempmin=float(r.tempmin), humidity=float(r.humidity), precip_hours=float(r.precip_hours))
    else:
        om = cuaca_open_meteo(f'{tgl:%Y-%m-%d}') if pakai_eksternal else None
        if om:
            awal_isi = dict(libur=False, cuti=False, ramadhan=False,
                            suhu=float(np.clip(round(om['tempmax'], 1), 15, 45)),
                            hujan=float(np.clip(round(om['precip'], 1), 0, 200)))
            dasar = dict(tempmin=om['tempmin'], humidity=om['humidity'], precip_hours=om['precip_hours'])
        else:
            awal_isi = dict(libur=False, cuti=False, ramadhan=False,
                            suhu=round(float(bulan.tempmax.mean()), 1), hujan=round(float(bulan.precip.mean()), 1))
            dasar = dict(tempmin=None, humidity=float(bulan.humidity.mean()), precip_hours=None)
    kunci = f'{prefix}_{tgl:%Y%m%d}'
    kunci_isian = tercatat or not pakai_eksternal
    k = st.columns([1, 1, 1, 1, 1])
    libur = k[0].checkbox('Libur nasional', awal_isi['libur'], key=f'{kunci}_libur', disabled=kunci_isian)
    cuti = k[1].checkbox('Cuti bersama', awal_isi['cuti'], key=f'{kunci}_cuti', disabled=kunci_isian)
    ramadhan = k[2].checkbox('Ramadan', awal_isi['ramadhan'], key=f'{kunci}_ramadhan', disabled=kunci_isian)
    suhu = k[3].number_input('Suhu maksimum (C)', 15.0, 45.0, awal_isi['suhu'], 0.5, key=f'{kunci}_suhu',
                             disabled=kunci_isian)
    hujan = k[4].number_input('Curah hujan (mm)', 0.0, 200.0, awal_isi['hujan'], 1.0, key=f'{kunci}_hujan',
                              disabled=kunci_isian)

    selisih_suhu = float((bulan.tempmax - bulan.tempmin).mean())
    rasio_jam = float(bulan.precip_hours.sum() / bulan.precip.sum()) if bulan.precip.sum() > 0 else 1 / 1.6
    suhu_asli = dasar['tempmin'] is not None and abs(suhu - awal_isi['suhu']) < 1e-9
    hujan_asli = dasar['precip_hours'] is not None and abs(hujan - awal_isi['hujan']) < 1e-9
    cuaca = {'tempmax': suhu,
             'tempmin': dasar['tempmin'] if suhu_asli else suhu - selisih_suhu,
             'humidity': dasar['humidity'],
             'precip': hujan,
             'precip_hours': dasar['precip_hours'] if hujan_asli else min(24.0, hujan * rasio_jam)}
    hari_khusus = {'libur_nasional': libur, 'cuti': cuti, 'ramadhan': ramadhan}

    if not pakai_eksternal:
        st.caption('Varian ini tidak membaca cuaca dan hari libur, jadi isian di atas tidak dipakai.')
    elif tercatat:
        nama = baris.iloc[0].nama_libur if not baris.empty else None
        ket = f', {nama}' if nama and nama != 'Bukan libur' else ''
        st.caption(f'Terisi otomatis dari catatan DWH untuk {bln(tgl, True)} ({baris.iloc[0].nama_hari}{ket}). '
                   'Model memakai catatan ini, sehingga hasilnya bisa dibandingkan dengan penjualan sebenarnya.')
    else:
        if om:
            asal_cuaca = ('Cuaca diambil dari arsip Open-Meteo untuk tanggal ini.' if om['sumber'] == 'arsip'
                          else 'Cuaca diambil dari ramalan Open-Meteo untuk tanggal ini.')
        else:
            asal_cuaca = (f'Open-Meteo tidak bisa dihubungi, jadi cuaca diisi rata-rata bulan '
                          f'{BULAN_PENUH[tgl.month - 1]} dari data sebelumnya.')
        st.caption(f'Kalender di DWH berakhir {bln(tgl_akhir_data, True)}, jadi tanggal ini diisi sebagai hari '
                   f'biasa. {asal_cuaca} Isian bisa diubah.')
    return cuaca, hari_khusus, libur or cuti or ramadhan


with tab6:
    kepala_tab('tab_simulasi', 'Simulasi produksi', 'Masukkan produk dan tanggal, model menghitung usulan jumlah produksinya.')
    if not SIMULASI_SIAP:
        st.error(f'Modul simulasi tidak dapat dimuat: {ALASAN_SIMULASI}')
    elif not DIR_MODEL.exists():
        st.info('Berkas model belum ada. Jalankan Run_ML.ps1 lebih dulu, lalu muat ulang halaman ini.')
    else:
        st.markdown('#### Satu produk')
        mentah = data_mentah()
        tgl_akhir_data = mentah.tanggal.max()
        nama_per_sku = mentah.drop_duplicates('sku').set_index('sku').nama_produk

        baris1 = st.columns([2, 1, 1])
        sku_sim = baris1[0].selectbox('Produk', sorted(mentah.sku.unique()),
                                      format_func=lambda s: f'{nama_per_sku[s]} ({s})')
        nama_varian = {'tanpa_eksternal': 'Tanpa fitur eksternal',
                       'dengan_eksternal': 'Dengan cuaca dan kalender'}
        _pilih = evaluasi[evaluasi.dipilih & evaluasi.varian_fitur.isin(list(nama_varian))]
        varian_terpilih = _pilih.varian_fitur.iloc[0] if not _pilih.empty else 'tanpa_eksternal'
        varian = baris1[1].selectbox('Model', list(nama_varian), format_func=nama_varian.get,
                                     index=list(nama_varian).index(varian_terpilih),
                                     help='Varian dengan cuaca dan kalender ikut membaca hujan, suhu, '
                                          'hari libur, dan Ramadan.')
        tgl_sim = baris1[2].date_input('Tanggal yang diperkirakan', (tgl_akhir_data + pd.Timedelta(days=1)).date(),
                                       min_value=(mentah.tanggal.min() + pd.Timedelta(days=40)).date(),
                                       max_value=(tgl_akhir_data + pd.Timedelta(days=14)).date())
        tgl_sim = pd.Timestamp(tgl_sim)

        baris2 = st.columns([1, 1, 2])
        pengali = baris2[0].slider('Asumsi permintaan 28 hari terakhir', 0.6, 1.5, 1.0, 0.05,
                                   help='Geser untuk menguji keadaan saat permintaan sedang naik atau turun. '
                                        'Hanya berlaku untuk tanggal sesudah data terakhir.')
        cadangan = baris2[1].slider('Cadangan produksi', 0, 50, 10, 5, format='%d%%',
                                    help='Tambahan di atas prediksi supaya tidak kehabisan stok')
        pakai_eksternal = varian == 'dengan_eksternal'
        st.markdown('###### Keadaan hari yang diperkirakan')
        cuaca_sim, hari_khusus, hari_besar = isi_keadaan('s1', tgl_sim, tgl_akhir_data, pakai_eksternal)
        musiman = evaluasi[evaluasi.nama_model == 'xgboost_uji_musiman'].set_index('varian_fitur').wape
        if not pakai_eksternal and hari_besar:
            banding = (f' (WAPE {float(musiman["dengan_eksternal"]):.1%} berbanding '
                       f'{float(musiman["tanpa_eksternal"]):.1%})'
                       if {'dengan_eksternal', 'tanpa_eksternal'} <= set(musiman.index) else '')
            st.warning('Tanggal ini hari khusus, tetapi varian tanpa fitur eksternal tidak membaca hari libur. '
                       f'Pada uji Ramadan dan Lebaran 2026, varian dengan cuaca dan kalender lebih akurat{banding}.')

        if st.button('Hitung perkiraan', type='primary'):
            model_sim, fitur_sim = model_simulasi(varian)
            try:
                jalur = sim.jalankan(mentah, sku_sim, tgl_sim, model_sim, fitur_sim, cuaca_sim,
                                     hari_khusus, pengali)
            except Exception as galat:
                st.error(f'Simulasi gagal: {galat}')
                jalur = None

            if jalur is not None and not jalur.empty:
                akhir = jalur.iloc[-1]
                prediksi = float(akhir.prediksi)
                usulan = prediksi * (1 + cadangan / 100)
                riwayat = mentah[mentah.sku == sku_sim].sort_values('tanggal')
                rata_jual = float(riwayat.penjualan_pelanggan.tail(28).mean())
                harga_sku = float(riwayat.harga_jual.iloc[-1])

                m = st.columns(4)
                m[0].metric('Perkiraan penjualan', f'{prediksi:.1f} unit',
                            f'{(prediksi / rata_jual - 1):+.0%} vs rata-rata 28 hari' if rata_jual else None)
                m[1].metric(f'Usulan produksi (cadangan {cadangan}%)', f'{usulan:.0f} unit')
                m[2].metric('Nilai pada harga jual', rupiah(usulan * harga_sku))
                m[3].metric('Rata-rata penjualan 28 hari', f'{rata_jual:.1f} unit')

                if pd.notna(akhir.aktual):
                    selisih = prediksi - float(akhir.aktual)
                    st.info(f'Tanggal ini ada di dalam periode data, jadi hasilnya bisa diuji. '
                            f'Aktualnya {akhir.aktual:.0f} unit, prediksinya {prediksi:.1f} unit, '
                            f'selisih {selisih:+.1f} unit.')
                else:
                    hari_ke_depan = (tgl_sim - tgl_akhir_data).days
                    st.caption(f'Tanggal ini {hari_ke_depan} hari sesudah data terakhir '
                               f'({tgl_akhir_data:%d %b %Y}), jadi prediksi dibuat berulang hari demi hari. '
                               'Makin jauh tanggalnya, makin besar ketidakpastiannya, karena riwayat yang '
                               'dipakai sebagian berasal dari prediksi sebelumnya, bukan penjualan nyata.')

                fig = go.Figure()
                if pd.notna(akhir.aktual):
                    # Tanggal di dalam data: tampilkan 30 hari sebelum sampai 7 hari sesudahnya,
                    # dan perkiraan sebagai satu titik pada tanggal itu saja.
                    ekor = riwayat[(riwayat.tanggal > tgl_sim - pd.Timedelta(days=30)) &
                                   (riwayat.tanggal <= tgl_sim + pd.Timedelta(days=7))]
                    fig.add_trace(go.Scatter(x=ekor.tanggal, y=ekor.penjualan_pelanggan, name='Penjualan tercatat',
                                             mode='lines', line=dict(color=C_BIRU, width=2),
                                             hovertemplate='%{y:.0f} unit<extra>Tercatat</extra>'))
                    fig.add_trace(go.Scatter(x=[tgl_sim], y=[prediksi], name='Perkiraan model',
                                             mode='markers', marker=dict(color=C_ORANYE, size=12, symbol='diamond'),
                                             hovertemplate='%{y:.1f} unit<extra>Perkiraan</extra>'))
                    fig.add_vline(x=tgl_sim, line=dict(color=C_ORANYE, width=1, dash='dot'))
                else:
                    ekor = riwayat.tail(30)
                    fig.add_trace(go.Scatter(x=ekor.tanggal, y=ekor.penjualan_pelanggan, name='Penjualan tercatat',
                                             mode='lines', line=dict(color=C_BIRU, width=2),
                                             hovertemplate='%{y:.0f} unit<extra>Tercatat</extra>'))
                    sambung = pd.concat([ekor.tail(1)[['tanggal']].assign(prediksi=ekor.penjualan_pelanggan.iloc[-1]),
                                         jalur[['tanggal', 'prediksi']]])
                    fig.add_trace(go.Scatter(x=sambung.tanggal, y=sambung.prediksi, name='Perkiraan model',
                                             mode='lines+markers', line=dict(color=C_ORANYE, width=2, dash='dash'),
                                             marker=dict(size=8), hovertemplate='%{y:.1f} unit<extra>Perkiraan</extra>'))
                fig.update_layout(hovermode='x unified')
                st.plotly_chart(tata_letak(fig, 340, 'unit per hari'), use_container_width=True)
                tabel_data(jalur.assign(prediksi=jalur.prediksi.round(2)), 'jalur perkiraan')

                st.caption('Usulan produksi adalah perkiraan penjualan ditambah cadangan. Cadangan yang besar '
                           'menurunkan risiko kehabisan stok tetapi menaikkan risiko produk ditarik, dan '
                           f'produk ini punya batas simpan {int(riwayat.batas_simpan_hari.iloc[-1])} hari.')


        st.divider()
        st.subheader('Rencana produksi seluruh produk untuk satu tanggal')
        st.caption('Bagian ini menghitung perkiraan untuk 110 produk sekaligus, lalu menyusunnya menjadi '
                   'daftar jumlah produksi yang bisa diunduh.')
        baris3 = st.columns([1, 1, 1])
        tgl_rencana = baris3[0].date_input('Tanggal rencana', (tgl_akhir_data + pd.Timedelta(days=1)).date(),
                                           min_value=(mentah.tanggal.min() + pd.Timedelta(days=40)).date(),
                                           max_value=(tgl_akhir_data + pd.Timedelta(days=14)).date(),
                                           key='tgl_rencana')
        varian_rencana = baris3[1].selectbox('Model', list(nama_varian), format_func=nama_varian.get,
                                             index=list(nama_varian).index(varian_terpilih), key='varian_rencana')
        cadangan_rencana = baris3[2].slider('Cadangan produksi', 0, 50, 10, 5, format='%d%%',
                                            key='cadangan_rencana')
        tgl_rencana = pd.Timestamp(tgl_rencana)
        st.markdown('###### Keadaan hari rencana')
        cuaca_rencana, khusus_rencana, _ = isi_keadaan('s2', tgl_rencana, tgl_akhir_data,
                                                       varian_rencana == 'dengan_eksternal')

        if st.button('Susun rencana produksi'):
            model_rc, fitur_rc = model_simulasi(varian_rencana)
            with st.spinner('Menghitung perkiraan untuk seluruh produk...'):
                rencana = sim.rencana_harian(mentah, tgl_rencana, model_rc, fitur_rc, cuaca_rencana, khusus_rencana)

            rencana['usulan_produksi'] = (rencana.prediksi * (1 + cadangan_rencana / 100)).round()
            rencana['nilai_usulan'] = rencana.usulan_produksi * rencana.harga_jual
            kebiasaan = (harian[harian.tanggal > harian.tanggal.max() - pd.Timedelta(days=28)]
                         .groupby('sku').produksi.mean())
            rencana['rata_produksi_28_hari'] = rencana.sku.map(kebiasaan).round(1)
            rencana['selisih_vs_kebiasaan'] = (rencana.usulan_produksi - rencana.rata_produksi_28_hari).round(1)

            total_usulan = float(rencana.usulan_produksi.sum())
            total_kebiasaan = float(rencana.rata_produksi_28_hari.sum())
            m = st.columns(4)
            m[0].metric('Total usulan produksi', f'{total_usulan:,.0f} unit'.replace(',', '.'))
            m[1].metric('Kebiasaan produksi harian', f'{total_kebiasaan:,.0f} unit'.replace(',', '.'),
                        help='Rata-rata produksi harian 28 hari terakhir, seluruh produk')
            m[2].metric('Selisih', f'{total_usulan - total_kebiasaan:+,.0f} unit'.replace(',', '.'),
                        f'{(total_usulan / total_kebiasaan - 1):+.1%}' if total_kebiasaan else None)
            m[3].metric('Nilai pada harga jual', rupiah(float(rencana.nilai_usulan.sum())))

            if 'aktual' in rencana and rencana.aktual.notna().any():
                galat = (rencana.aktual - rencana.prediksi).abs().sum() / rencana.aktual.sum()
                aktual_txt = f'{rencana.aktual.sum():,.0f}'.replace(',', '.')
                prediksi_txt = f'{rencana.prediksi.sum():,.0f}'.replace(',', '.')
                st.info(f'Tanggal ini ada di dalam periode data. Penjualan aktualnya {aktual_txt} unit '
                        f'dan prediksinya {prediksi_txt} unit, galat {galat:.1%} dari penjualan.')

            tampil = rencana.sort_values('usulan_produksi', ascending=False)[
                ['sku', 'nama_produk', 'kategori_produk', 'batas_simpan_hari', 'prediksi', 'usulan_produksi',
                 'rata_produksi_28_hari', 'selisih_vs_kebiasaan', 'nilai_usulan']]
            st.dataframe(tampil.assign(prediksi=tampil.prediksi.round(1)), use_container_width=True,
                         hide_index=True, height=420)
            st.download_button('Unduh rencana sebagai CSV',
                               tampil.to_csv(index=False).encode('utf-8'),
                               file_name=f'rencana_produksi_{tgl_rencana:%Y%m%d}.csv', mime='text/csv')
            st.caption('Kolom selisih membandingkan usulan dengan kebiasaan produksi 28 hari terakhir. '
                       'Nilai negatif berarti model menyarankan produksi lebih sedikit daripada kebiasaan, '
                       'yang biasanya menurunkan jumlah produk yang ditarik.')


# ----------------------------------------------------------------------------- tab 5
with tab5:
    kepala_tab('tab_kualitas', 'Kualitas data', 'Bukti bahwa angka di halaman ini berasal dari muatan yang bersih.')
    st.subheader('Pelanggaran aturan kualitas data')
    kd = ambil('SELECT * FROM mart.v_kualitas_data')
    if kd.empty:
        st.markdown(f'<span style="color:{ST_BAIK}">✓ Tidak ada pelanggaran aturan kualitas data yang tercatat pada '
                    f'muatan terakhir.</span>', unsafe_allow_html=True)
    else:
        st.markdown(f'<span style="color:{ST_WASPADA}">⚠ Ada {len(kd)} kode aturan dengan pelanggaran.</span>',
                    unsafe_allow_html=True)
        st.dataframe(kd, use_container_width=True, hide_index=True)

    try:
        riwayat_kualitas = ambil('SELECT * FROM mart.v_riwayat_kualitas_data ORDER BY batch_id DESC')
    except Exception:
        riwayat_kualitas = pd.DataFrame()          # view belum ada sebelum migrasi 16 dijalankan
    if not riwayat_kualitas.empty:
        ditolak = riwayat_kualitas[~riwayat_kualitas.batch_aktif.fillna(False)]
        with st.expander(f'Riwayat quality gate ({len(riwayat_kualitas)} catatan)'):
            st.caption('Baris dari batch yang tidak aktif berasal dari transform yang ditolak quality '
                       'gate. Data itu tidak pernah dimuat ke DWH, jadi tidak memengaruhi angka di '
                       'halaman ini. Catatannya disimpan sebagai jejak audit.')
            st.dataframe(riwayat_kualitas, use_container_width=True, hide_index=True)
        if not ditolak.empty:
            jumlah_tolak = f'{int(ditolak.jumlah_baris.sum()):,}'.replace(',', '.')
            st.caption(f'Quality gate pernah menolak {jumlah_tolak} baris pada '
                       f'{ditolak.batch_id.nunique()} batch, dan muatan DWH tetap bersih.')

    st.subheader('Riwayat proses ETL')
    log = ambil("""SELECT batch_id, nama_proses, status, waktu_mulai, waktu_selesai,
                          baris_dibaca, baris_dimuat, pesan_error
                   FROM dw.log_etl ORDER BY batch_id DESC LIMIT 30""")
    gagal = int((log.status == 'GAGAL').sum())
    berjalan = int((log.status == 'BERJALAN').sum())
    kol = st.columns(3)
    kol[0].metric('Proses tercatat (30 terakhir)', len(log))
    kol[1].metric('Berstatus gagal', gagal, delta_color='inverse')
    kol[2].metric('Masih berjalan', berjalan)
    if gagal:
        st.markdown(f'<span style="color:{ST_KRITIS}">⚠ Ada {gagal} proses berstatus GAGAL pada 30 catatan terakhir. '
                    f'Kolom pesan_error memuat kode kesalahannya.</span>', unsafe_allow_html=True)
    st.dataframe(log, use_container_width=True, hide_index=True)

    st.subheader('Cakupan data')
    kol = st.columns(4)
    kol[0].metric('Baris fakta stok harian', f'{len(harian):,}'.replace(',', '.'))
    kol[1].metric('Hari tercakup', f'{harian.tanggal.nunique():,}'.replace(',', '.'))
    kol[2].metric('SKU', harian.sku.nunique())
    kol[3].metric('Hari cuaca tercatat', f'{len(cuaca_harian):,}'.replace(',', '.'))
