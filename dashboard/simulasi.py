"""Simulasi rencana produksi: pengguna memasukkan SKU, tanggal, dan asumsi, lalu model memberi
perkiraan penjualan untuk hari itu.

Prediksi dibuat berulang hari demi hari. Hasil hari ini dipakai sebagai riwayat untuk hari berikutnya,
karena fitur model seluruhnya berasal dari hari-hari sebelumnya.
"""
import numpy as np
import pandas as pd

import ml_pipeline as mp

KOLOM_PRODUK = ['sku', 'nama_produk', 'kategori_produk', 'lokasi_simpan', 'batas_simpan_hari',
                'harga_jual', 'satuan']
KOLOM_CUACA = ['tempmax', 'tempmin', 'humidity', 'precip', 'precip_hours']


def kategori_acuan(df_penuh: pd.DataFrame) -> dict:
    """Daftar kategori persis seperti saat model dilatih.

    Simulasi hanya memakai satu SKU, sehingga daftar kategorinya menyusut dibanding saat pelatihan.
    Versi XGBoost yang dipakai sekarang memetakan kategori memakai labelnya, jadi hasilnya kebetulan
    tetap sama. Pemetaan itu tidak dijamin untuk versi pustaka lain, dan kalau berubah menjadi
    berbasis kode angka, prediksinya akan salah tanpa memunculkan pesan kesalahan. Karena itu daftar
    kategori selalu diambil dari dataset penuh. Kesetaraannya diuji di dokumentasi/13_simulasi.md.
    """
    return {'sku_cat': pd.Index(sorted(df_penuh['sku'].dropna().unique())),
            'kategori_cat': pd.Index(sorted(df_penuh['kategori_produk'].dropna().unique())),
            'lokasi_cat': pd.Index(sorted(df_penuh['lokasi_simpan'].dropna().unique()))}


def _samakan_kategori(df: pd.DataFrame, acuan: dict) -> pd.DataFrame:
    asal = {'sku_cat': 'sku', 'kategori_cat': 'kategori_produk', 'lokasi_cat': 'lokasi_simpan'}
    for kolom, daftar in acuan.items():
        df[kolom] = pd.Categorical(df[asal[kolom]], categories=daftar)
    return df


class _Model:
    """Pembungkus tipis Booster XGBoost dengan metode predict(DataFrame).

    Dashboard tidak memakai XGBRegressor karena kelas itu membutuhkan scikit-learn, yang tidak
    dipasang di container dashboard. Booster membaca berkas model yang sama dan memakai seluruh
    pohon, sehingga hasilnya identik dengan XGBRegressor.predict.
    """

    def __init__(self, booster):
        self.booster = booster

    def predict(self, df):
        import xgboost as xgb
        return self.booster.predict(xgb.DMatrix(df, enable_categorical=True))


def muat_model(berkas, fitur):
    import xgboost as xgb
    booster = xgb.Booster()
    booster.load_model(str(berkas))
    if booster.feature_names != list(fitur):
        raise ValueError('Daftar fitur pada berkas model tidak sama dengan yang diharapkan dashboard.')
    return _Model(booster)


def _baris_baru(contoh: pd.Series, tanggal: pd.Timestamp, cuaca: dict, hari_khusus: dict, ditarik: float) -> dict:
    baris = {kolom: contoh[kolom] for kolom in KOLOM_PRODUK}
    baris.update({
        'tanggal': tanggal, 'penjualan_pelanggan': np.nan, 'jumlah_ditarik': ditarik, 'flag_habis': False,
        'hari_dalam_minggu': tanggal.isoweekday(), 'hari_dalam_bulan': tanggal.day,
        'is_weekend': tanggal.isoweekday() >= 6, 'is_libur_sekolah': np.nan, 'dasar_libur_sekolah': None,
        'is_ramadhan': bool(hari_khusus.get('ramadhan')), 'is_cuti_bersama': bool(hari_khusus.get('cuti')),
        'is_libur_nasional': bool(hari_khusus.get('libur_nasional'))})
    baris.update({k: cuaca.get(k) for k in KOLOM_CUACA})
    return baris


def jalankan(df_penuh: pd.DataFrame, sku: str, tanggal_target: pd.Timestamp, model, fitur,
             cuaca: dict, hari_khusus: dict, pengali_permintaan: float = 1.0) -> pd.DataFrame:
    """Kembalikan jalur prediksi dari hari sesudah data terakhir sampai tanggal target.

    Kalau tanggal target masih berada di dalam periode data, prediksi dibuat satu langkah memakai
    riwayat yang sebenarnya, sehingga hasilnya bisa dibandingkan dengan angka aktual.
    """
    acuan = kategori_acuan(df_penuh)
    riwayat = df_penuh[df_penuh.sku == sku].sort_values('tanggal').copy()
    if riwayat.empty:
        raise ValueError(f'SKU {sku} tidak ada di dataset.')
    tanggal_akhir = riwayat.tanggal.max()
    ditarik_biasa = float(riwayat.jumlah_ditarik.tail(28).mean())

    if pengali_permintaan != 1.0:
        baru = riwayat.tail(28).index
        riwayat.loc[baru, 'penjualan_pelanggan'] = (riwayat.loc[baru, 'penjualan_pelanggan']
                                                    * pengali_permintaan).round()

    if tanggal_target <= tanggal_akhir:
        kerja = _samakan_kategori(mp.build_features(riwayat), acuan)
        baris = kerja[kerja.tanggal == tanggal_target]
        if baris.empty:
            raise ValueError('Tanggal itu tidak ada dalam data SKU ini.')
        nilai = float(np.clip(model.predict(baris[fitur])[0], 0, None))
        return pd.DataFrame([{'tanggal': tanggal_target, 'prediksi': nilai,
                              'aktual': float(baris.y.iloc[0]), 'jenis': 'uji pada data historis'}])

    hasil = []
    contoh = riwayat.iloc[-1]
    for tanggal in pd.date_range(tanggal_akhir + pd.Timedelta(days=1), tanggal_target):
        riwayat = pd.concat([riwayat, pd.DataFrame([_baris_baru(contoh, tanggal, cuaca, hari_khusus,
                                                                ditarik_biasa)])], ignore_index=True)
        kerja = _samakan_kategori(mp.build_features(riwayat.copy()), acuan)
        nilai = float(np.clip(model.predict(kerja.tail(1)[fitur])[0], 0, None))
        riwayat.loc[riwayat.index[-1], 'penjualan_pelanggan'] = round(nilai)
        hasil.append({'tanggal': tanggal, 'prediksi': nilai, 'aktual': np.nan,
                      'jenis': 'ramalan ke depan'})
    return pd.DataFrame(hasil)


def rencana_harian(df_penuh: pd.DataFrame, tanggal_target: pd.Timestamp, model, fitur,
                   cuaca: dict, hari_khusus: dict) -> pd.DataFrame:
    """Perkiraan penjualan seluruh SKU untuk satu tanggal, dipakai sebagai dasar rencana produksi.

    Semua SKU dihitung bersama dalam satu bingkai data, bukan satu per satu, supaya satu hari cukup
    sekali pemanggilan model dan hasilnya sama dengan jalur pipeline ML.
    """
    acuan = kategori_acuan(df_penuh)
    riwayat = df_penuh.sort_values(['sku', 'tanggal']).reset_index(drop=True).copy()
    tanggal_akhir = riwayat.tanggal.max()
    kolom_hasil = ['sku', 'nama_produk', 'kategori_produk', 'harga_jual', 'batas_simpan_hari']

    if tanggal_target <= tanggal_akhir:
        kerja = _samakan_kategori(mp.build_features(riwayat), acuan)
        pilih = kerja[kerja.tanggal == tanggal_target]
        if pilih.empty:
            raise ValueError('Tanggal itu tidak ada dalam data.')
        nilai = np.clip(model.predict(pilih[fitur]), 0, None)
        return pilih[kolom_hasil].assign(prediksi=nilai, aktual=pilih['y'].to_numpy()).reset_index(drop=True)

    ditarik_biasa = riwayat.groupby('sku').jumlah_ditarik.apply(lambda s: float(s.tail(28).mean()))
    hasil = None
    for tanggal in pd.date_range(tanggal_akhir + pd.Timedelta(days=1), tanggal_target):
        contoh = riwayat.groupby('sku', as_index=False).tail(1)
        baru = pd.DataFrame([_baris_baru(baris, tanggal, cuaca, hari_khusus, ditarik_biasa[baris['sku']])
                             for _, baris in contoh.iterrows()])
        riwayat = (pd.concat([riwayat, baru], ignore_index=True)
                   .sort_values(['sku', 'tanggal']).reset_index(drop=True))
        kerja = _samakan_kategori(mp.build_features(riwayat.copy()), acuan)
        pilih = kerja.index[kerja.tanggal == tanggal]
        nilai = np.clip(model.predict(kerja.loc[pilih, fitur]), 0, None)
        riwayat.loc[pilih, 'penjualan_pelanggan'] = np.round(nilai)
        hasil = kerja.loc[pilih, kolom_hasil].assign(prediksi=nilai, aktual=np.nan).reset_index(drop=True)
    return hasil
