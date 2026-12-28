"""ML peramalan penjualan_pelanggan per SKU per hari (satu langkah ke depan), dari DWH.

Alur: mart.v_ml_dataset -> fitur (hanya informasi hari sebelumnya + kalender/cuaca hari target)
      -> baseline (MA7, seasonal naive 7) -> XGBoost tanpa/dengan fitur eksternal
      -> perbandingan, pemilihan model, uji drift, uji ketahanan musiman (Ramadan/Lebaran 2026)
      -> hasil ke dw.fact_prediksi_penjualan dan dw.hasil_evaluasi_model + berkas laporan.

Aturan anti-kebocoran: tidak ada masuk/terjual/stok pada hari target sebagai fitur. Semua lag dan
rolling digeser satu hari. Pemisahan kronologis 80:20 berdasarkan tanggal (bukan acak).
"""
import json
import os
from pathlib import Path
import time
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings('ignore', category=FutureWarning)
ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.getenv('ML_OUTPUT_DIR', ROOT / 'data' / 'ml_output'))
SEED = 42
TARGET = 'penjualan_pelanggan'
STRESS_TRAIN_END, STRESS_TEST_START, STRESS_TEST_END = '2026-02-14', '2026-02-15', '2026-04-10'
# hiperparameter tetap untuk backtest rolling-origin: ditetapkan di muka, sama untuk setiap lipatan,
# supaya tidak ada informasi periode uji yang ikut menentukan model.
BACKTEST_PARAMS = {'max_depth': 4, 'learning_rate': 0.05, 'min_child_weight': 5}
BACKTEST_OBJECTIVE, BACKTEST_TREES, BACKTEST_FOLDS, BACKTEST_WINDOW = 'count:poisson', 200, 3, 60

# ---------- fitur ----------
LAG_FEATURES = ['y_lag1', 'y_lag7', 'y_lag14', 'y_lag30', 'y_roll7_mean', 'y_roll30_mean', 'y_roll7_std']
RETURN_FEATURES = ['ditarik_lag1', 'ditarik_roll7_mean', 'tarik_rate_roll28', 'habis_lag1', 'habis_roll7_mean']
PRODUCT_FEATURES = ['sku_cat', 'kategori_cat', 'lokasi_cat', 'batas_simpan_hari', 'harga_jual']
CALENDAR_FEATURES = ['hari_dalam_minggu', 'hari_dalam_bulan', 'is_weekend', 'bulan']
EXTERNAL_WEATHER = ['tempmax', 'tempmin', 'humidity', 'precip', 'precip_hours']
EXTERNAL_CALENDAR = ['is_libur_nasional', 'is_cuti_bersama', 'is_ramadhan', 'is_libur_sekolah']
FEATURES_NO_EXT = LAG_FEATURES + RETURN_FEATURES + PRODUCT_FEATURES + CALENDAR_FEATURES
FEATURES_EXT = FEATURES_NO_EXT + EXTERNAL_WEATHER + EXTERNAL_CALENDAR
GROUPS = {
    'Riwayat penjualan (lag, rolling)': LAG_FEATURES,
    'Riwayat penarikan dan stok habis': RETURN_FEATURES,
    'Atribut produk': PRODUCT_FEATURES,
    'Kalender dasar (hari, bulan)': CALENDAR_FEATURES,
    'Cuaca (Open-Meteo)': EXTERNAL_WEATHER,
    'Hari libur, cuti, Ramadan, libur sekolah': EXTERNAL_CALENDAR,
}


def get_engine():
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL
    url = URL.create('postgresql+psycopg2', username=os.environ['DWH_USER'], password=os.environ.get('DWH_PASSWORD'),
                     host=os.getenv('DWH_HOST', 'dwh-db'), port=int(os.getenv('DWH_PORT', '5432')),
                     database=os.environ['DWH_DB'])
    return create_engine(url)


def load_dataset(engine):
    df = pd.read_sql('SELECT * FROM mart.v_ml_dataset', engine)
    df['tanggal'] = pd.to_datetime(df['tanggal'])
    for col in ['harga_jual', 'tempmax', 'tempmin', 'humidity', 'precip', 'precip_hours']:
        df[col] = pd.to_numeric(df[col], errors='coerce')
    return df.sort_values(['sku', 'tanggal']).reset_index(drop=True)


def build_features(df):
    """Fitur riwayat per SKU. Semua nilai diambil dari hari sebelum hari target (shift minimal 1)."""
    g = df.groupby('sku', sort=False)
    y = df[TARGET].astype(float)
    df['y'] = y
    shifted = g[TARGET].shift(1)
    for lag in (1, 7, 14, 30):
        df[f'y_lag{lag}'] = g[TARGET].shift(lag)
    df['y_roll7_mean'] = shifted.groupby(df['sku']).rolling(7, min_periods=3).mean().reset_index(level=0, drop=True)
    df['y_roll30_mean'] = shifted.groupby(df['sku']).rolling(30, min_periods=10).mean().reset_index(level=0, drop=True)
    df['y_roll7_std'] = shifted.groupby(df['sku']).rolling(7, min_periods=3).std().reset_index(level=0, drop=True)
    ditarik = g['jumlah_ditarik'].shift(1)
    df['ditarik_lag1'] = ditarik
    df['ditarik_roll7_mean'] = ditarik.groupby(df['sku']).rolling(7, min_periods=3).mean().reset_index(level=0, drop=True)
    sum_tarik = ditarik.groupby(df['sku']).rolling(28, min_periods=7).sum().reset_index(level=0, drop=True)
    terjual = df[TARGET] + df['jumlah_ditarik']          # terjual = penjualan_pelanggan + ditarik
    sum_jual = terjual.groupby(df['sku']).shift(1).groupby(df['sku']).rolling(28, min_periods=7).sum().reset_index(level=0, drop=True)
    df['tarik_rate_roll28'] = sum_tarik / sum_jual.replace(0, np.nan)
    habis = g['flag_habis'].shift(1).astype(float)
    df['habis_lag1'] = habis
    df['habis_roll7_mean'] = habis.groupby(df['sku']).rolling(7, min_periods=3).mean().reset_index(level=0, drop=True)
    df['bulan'] = df['tanggal'].dt.month
    for col in ['sku', 'kategori_produk', 'lokasi_simpan']:
        df[{'sku': 'sku_cat', 'kategori_produk': 'kategori_cat', 'lokasi_simpan': 'lokasi_cat'}[col]] = df[col].astype('category')
    for col in ['is_weekend', 'is_libur_nasional', 'is_cuti_bersama', 'is_ramadhan', 'is_libur_sekolah']:
        df[col] = df[col].map({True: 1.0, False: 0.0})        # NULL tetap NaN (belum terverifikasi)
    df['batas_simpan_hari'] = pd.to_numeric(df['batas_simpan_hari'], errors='coerce')
    df['ma7_baseline'] = df['y_roll7_mean']
    df['seasonal_naive7'] = df['y_lag7']
    return df


def metrics(actual, pred):
    actual, pred = np.asarray(actual, float), np.clip(np.asarray(pred, float), 0, None)
    err = actual - pred
    ss_tot = ((actual - actual.mean()) ** 2).sum()
    return {'mae': float(np.abs(err).mean()), 'rmse': float(np.sqrt((err ** 2).mean())),
            'r2': float(1 - (err ** 2).sum() / ss_tot), 'wape': float(np.abs(err).sum() / actual.sum())}


def wape_total_per_day(frame, col):
    daily = frame.groupby('tanggal').agg(a=('y', 'sum'), p=(col, 'sum'))
    return float((daily.a - daily.p).abs().sum() / daily.a.sum())


def split_by_date(df, ratio=0.8):
    dates = np.sort(df['tanggal'].unique())
    cut = dates[int(len(dates) * ratio) - 1]
    return df[df.tanggal <= cut].copy(), df[df.tanggal > cut].copy(), pd.Timestamp(cut)


def make_model(params, objective, n_estimators, early=None):
    import xgboost as xgb
    return xgb.XGBRegressor(objective=objective, n_estimators=n_estimators, tree_method='hist', enable_categorical=True,
                            random_state=SEED, n_jobs=2, subsample=0.8, colsample_bytree=0.8, early_stopping_rounds=early, **params)


def tune(train, features, log):
    """Pilih hiperparameter dengan validasi kronologis di dalam data latih (60 hari terakhir latih)."""
    last = train.tanggal.max()
    fit_part, val_part = train[train.tanggal <= last - pd.Timedelta(days=60)], train[train.tanggal > last - pd.Timedelta(days=60)]
    rows = []
    for objective in ('reg:squarederror', 'count:poisson'):
        for depth in (4, 6):
            for lr in (0.05, 0.1):
                params = {'max_depth': depth, 'learning_rate': lr, 'min_child_weight': 5}
                model = make_model(params, objective, 600, early=30)
                model.fit(fit_part[features], fit_part['y'], eval_set=[(val_part[features], val_part['y'])], verbose=False)
                pred = model.predict(val_part[features], iteration_range=(0, model.best_iteration + 1))
                m = metrics(val_part['y'], pred)
                rows.append({'objective': objective, 'max_depth': depth, 'learning_rate': lr,
                             'n_estimators_terbaik': int(model.best_iteration + 1), 'val_mae': m['mae'], 'val_wape': m['wape']})
                log(f"  tuning {objective} depth={depth} lr={lr}: val_wape={m['wape']:.4f} iter={model.best_iteration + 1}")
    table = pd.DataFrame(rows)
    best = table.sort_values('val_wape').iloc[0]
    return table, {'max_depth': int(best.max_depth), 'learning_rate': float(best.learning_rate), 'min_child_weight': 5}, \
        best.objective, int(best.n_estimators_terbaik)


def group_importance(model, features):
    score = model.get_booster().get_score(importance_type='gain')
    total = sum(score.values()) or 1.0
    rows = []
    for name, members in GROUPS.items():
        gain = sum(score.get(f, 0.0) for f in members if f in features)
        if any(f in features for f in members):
            rows.append({'kelompok_fitur': name, 'gain': gain, 'persen': 100 * gain / total})
    detail = pd.DataFrame([{'fitur': f, 'gain': score.get(f, 0.0), 'persen': 100 * score.get(f, 0.0) / total} for f in features])
    return pd.DataFrame(rows).sort_values('persen', ascending=False), detail.sort_values('persen', ascending=False)


def ks_drift(train, test):
    from scipy.stats import ks_2samp
    rows = []
    for col in ['y'] + EXTERNAL_WEATHER + ['y_roll30_mean']:
        a, b = train[col].dropna(), test[col].dropna()
        stat, p = ks_2samp(a, b)
        rows.append({'variabel': 'penjualan_pelanggan' if col == 'y' else col, 'rata_latih': a.mean(), 'rata_uji': b.mean(),
                     'ks_stat': stat, 'p_value': p, 'drift': bool(p < 0.01)})
    return pd.DataFrame(rows)


def uji_signifikansi(test, pasangan, n_ulang=2000):
    """Menguji apakah selisih WAPE antar model benar-benar berarti atau hanya kebetulan.

    Pengambilan contoh ulang dilakukan per tanggal, bukan per baris, karena galat pada hari yang sama
    saling berhubungan. Karena satu tanggal selalu ikut utuh, WAPE tiap contoh ulang bisa dihitung
    dari jumlah galat per tanggal, sehingga 2000 ulangan selesai seketika. Kalau selang 95 persen
    masih memuat angka nol, selisihnya belum bisa disebut berarti.
    """
    rng = np.random.default_rng(SEED)
    rows = []
    for nama_a, nama_b in pasangan:
        kol_a, kol_b = f'pred_{nama_a}', f'pred_{nama_b}'
        if kol_a not in test or kol_b not in test:
            continue
        per_hari = test.assign(
            galat_a=(test['y'] - test[kol_a]).abs(),
            galat_b=(test['y'] - test[kol_b]).abs()).groupby('tanggal').agg(
            ga=('galat_a', 'sum'), gb=('galat_b', 'sum'), y=('y', 'sum'))
        ga, gb, y = per_hari.ga.to_numpy(), per_hari.gb.to_numpy(), per_hari.y.to_numpy()
        asli = (ga.sum() - gb.sum()) / y.sum()
        pilih = rng.integers(0, len(y), size=(n_ulang, len(y)))
        contoh = (ga[pilih].sum(1) - gb[pilih].sum(1)) / y[pilih].sum(1)
        bawah, atas = np.percentile(contoh, [2.5, 97.5])
        rows.append({'model_a': nama_a, 'model_b': nama_b, 'selisih_wape': asli,
                     'batas_bawah_95': bawah, 'batas_atas_95': atas,
                     'berarti': bool(bawah > 0 or atas < 0),
                     'yang_lebih_baik': nama_b if asli > 0 else nama_a})
    return pd.DataFrame(rows)


def rolling_origin(df, log):
    """Backtest rolling-origin: beberapa titik potong berurutan, bukan satu split saja."""
    last = df.tanggal.max()
    rows = []
    for fold in range(BACKTEST_FOLDS, 0, -1):
        test_end = last - pd.Timedelta(days=(fold - 1) * BACKTEST_WINDOW)
        test_start = test_end - pd.Timedelta(days=BACKTEST_WINDOW - 1)
        tr = df[df.tanggal < test_start]
        te = df[(df.tanggal >= test_start) & (df.tanggal <= test_end)].dropna(subset=['ma7_baseline']).copy()
        label = f'{test_start.date()}..{test_end.date()}'
        m = metrics(te['y'], te['ma7_baseline'])
        rows.append({'lipatan': BACKTEST_FOLDS - fold + 1, 'periode_uji': label, 'model': 'ma7_baseline',
                     **m, 'wape_total_harian': wape_total_per_day(te.assign(p=te['ma7_baseline']), 'p')})
        for name, features in (('xgboost_tanpa_eksternal', FEATURES_NO_EXT), ('xgboost_dengan_eksternal', FEATURES_EXT)):
            model = make_model(BACKTEST_PARAMS, BACKTEST_OBJECTIVE, BACKTEST_TREES)
            model.fit(tr[features], tr['y'])
            te['p'] = np.clip(model.predict(te[features]), 0, None)
            m = metrics(te['y'], te['p'])
            rows.append({'lipatan': BACKTEST_FOLDS - fold + 1, 'periode_uji': label, 'model': name, **m,
                         'wape_total_harian': wape_total_per_day(te, 'p')})
        log(f'  backtest {label}: ' + ', '.join(f"{r['model']}={r['wape']:.4f}" for r in rows[-3:]))
    return pd.DataFrame(rows)


def make_plots(out, test, comp, groups, stress, backtest):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    palette = {'ma7': '#8a8f98', 'naive': '#c9a227', 'xgb_no': '#2f6fbb', 'xgb_ext': '#d1495b'}
    daily = test.groupby('tanggal').agg(aktual=('y', 'sum'), ma7=('pred_ma7', 'sum'), xgb_no=('pred_xgb_tanpa_eksternal', 'sum'),
                                        xgb_ext=('pred_xgb_dengan_eksternal', 'sum'))
    fig, ax = plt.subplots(figsize=(11, 4.2))
    ax.plot(daily.index, daily.aktual, color='black', lw=1.6, label='Aktual')
    ax.plot(daily.index, daily.ma7, color=palette['ma7'], lw=1, label='Baseline MA7')
    ax.plot(daily.index, daily.xgb_ext, color=palette['xgb_ext'], lw=1.2, label='XGBoost dengan fitur eksternal')
    ax.set_title('Total penjualan harian: aktual vs prediksi (periode uji)')
    ax.set_ylabel('unit per hari'); ax.legend(frameon=False); fig.tight_layout(); fig.savefig(out / 'aktual_vs_prediksi_total_harian.png', dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.6))
    ordered = comp.sort_values('wape', ascending=False)
    ax.barh(ordered['nama_model'] + ' (' + ordered['varian_fitur'] + ')', ordered['wape'] * 100, color='#2f6fbb')
    for i, v in enumerate(ordered['wape'] * 100):
        ax.text(v + 0.3, i, f'{v:.1f}%', va='center', fontsize=9)
    ax.set_xlabel('WAPE per SKU per hari (%), lebih kecil lebih baik'); ax.set_title('Perbandingan model pada periode uji')
    fig.tight_layout(); fig.savefig(out / 'perbandingan_model_wape.png', dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.4))
    g = groups.sort_values('persen')
    ax.barh(g['kelompok_fitur'], g['persen'], color='#2f6fbb')
    ax.set_xlabel('Kontribusi gain (%)'); ax.set_title('Kepentingan fitur per kelompok (XGBoost dengan eksternal)')
    fig.tight_layout(); fig.savefig(out / 'kepentingan_fitur_kelompok.png', dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(11, 4.2))
    d = stress.groupby('tanggal').agg(aktual=('y', 'sum'), ma7=('pred_ma7', 'sum'), tanpa=('pred_stress_tanpa', 'sum'), dengan=('pred_stress_dengan', 'sum'))
    ax.plot(d.index, d.aktual, color='black', lw=1.6, label='Aktual')
    ax.plot(d.index, d.ma7, color=palette['ma7'], lw=1, label='Baseline MA7')
    ax.plot(d.index, d.tanpa, color=palette['xgb_no'], lw=1.2, label='XGBoost tanpa eksternal')
    ax.plot(d.index, d.dengan, color=palette['xgb_ext'], lw=1.2, label='XGBoost dengan eksternal')
    ax.set_title('Uji ketahanan musiman: Ramadan dan Lebaran 2026 (model dilatih sampai 14 Feb 2026)')
    ax.set_ylabel('unit per hari'); ax.legend(frameon=False, ncol=2); fig.tight_layout(); fig.savefig(out / 'uji_musiman_ramadan_lebaran.png', dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 3.6))
    width, names = 0.26, ['ma7_baseline', 'xgboost_tanpa_eksternal', 'xgboost_dengan_eksternal']
    colors = [palette['ma7'], palette['xgb_no'], palette['xgb_ext']]
    folds = backtest.periode_uji.unique()
    x = np.arange(len(folds))
    for i, (nm, col) in enumerate(zip(names, colors)):
        vals = [backtest[(backtest.periode_uji == f) & (backtest.model == nm)].wape.iloc[0] * 100 for f in folds]
        ax.bar(x + (i - 1) * width, vals, width, label=nm.replace('_', ' '), color=col)
    ax.set_xticks(x); ax.set_xticklabels(folds, fontsize=8)
    ax.set_ylabel('WAPE (%)'); ax.set_title('Backtest rolling-origin: 3 titik potong berurutan')
    ax.legend(frameon=False, fontsize=8); fig.tight_layout(); fig.savefig(out / 'backtest_rolling_origin.png', dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(4.6, 4.6))
    sample = test.sample(min(4000, len(test)), random_state=SEED)
    ax.scatter(sample['y'], sample['pred_xgb_dengan_eksternal'], s=5, alpha=0.3, color='#2f6fbb')
    lim = max(sample['y'].max(), sample['pred_xgb_dengan_eksternal'].max())
    ax.plot([0, lim], [0, lim], color='black', lw=0.8)
    ax.set_xlabel('Aktual'); ax.set_ylabel('Prediksi'); ax.set_title('Aktual vs prediksi per SKU-hari (sampel)')
    fig.tight_layout(); fig.savefig(out / 'scatter_aktual_prediksi.png', dpi=150); plt.close(fig)


def run(engine=None, write_db=True, log=print):
    start = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    engine = engine or get_engine()
    log_batch = None
    if write_db:
        from sqlalchemy import text
        with engine.begin() as c:
            log_batch = c.execute(text("INSERT INTO dw.log_etl(nama_proses,status) VALUES ('ml_pipeline_v1','BERJALAN') RETURNING batch_id")).scalar_one()
    try:
        df = build_features(load_dataset(engine))
        log(f'dataset: {len(df)} baris, {df.sku.nunique()} SKU, {df.tanggal.min().date()}..{df.tanggal.max().date()}')
        train, test, cut = split_by_date(df)
        log(f'split kronologis 80:20 pada {cut.date()}: latih={len(train)} uji={len(test)}')
        results, models = [], {}

        # baseline pada baris uji yang punya riwayat
        test_eval = test.dropna(subset=['ma7_baseline', 'seasonal_naive7']).copy()
        test_eval['pred_ma7'] = test_eval['ma7_baseline']
        test_eval['pred_naive7'] = test_eval['seasonal_naive7']
        for name, col in (('ma7_baseline', 'pred_ma7'), ('seasonal_naive_7', 'pred_naive7')):
            m = metrics(test_eval['y'], test_eval[col])
            m['wape_total_harian'] = wape_total_per_day(test_eval, col)
            results.append({'nama_model': name, 'varian_fitur': 'baseline', **m,
                            'jumlah_data_latih': 0, 'jumlah_data_uji': len(test_eval)})

        tables = {}
        for label, features in (('tanpa_eksternal', FEATURES_NO_EXT), ('dengan_eksternal', FEATURES_EXT)):
            log(f'XGBoost {label}: tuning')
            tune_table, params, objective, n_iter = tune(train, features, log)
            tables[label] = tune_table.assign(varian_fitur=label)
            model = make_model(params, objective, n_iter)
            model.fit(train[features], train['y'])
            test_eval[f'pred_xgb_{label}'] = np.clip(model.predict(test_eval[features]), 0, None)
            m = metrics(test_eval['y'], test_eval[f'pred_xgb_{label}'])
            m['wape_total_harian'] = wape_total_per_day(test_eval, f'pred_xgb_{label}')
            results.append({'nama_model': 'xgboost', 'varian_fitur': label, **m,
                            'jumlah_data_latih': int(len(train)), 'jumlah_data_uji': int(len(test_eval))})
            models[label] = (model, features, params, objective, n_iter)
            log(f'  {label}: WAPE={m["wape"]:.4f} MAE={m["mae"]:.3f} RMSE={m["rmse"]:.3f} R2={m["r2"]:.3f}')

        comp = pd.DataFrame(results)
        # aturan pemilihan ditetapkan sebelum melihat hasil: WAPE per SKU-hari terkecil pada periode uji
        comp['dipilih'] = comp['wape'] == comp['wape'].min()
        chosen = comp.loc[comp.dipilih].iloc[0]
        log(f'model terpilih: {chosen.nama_model} ({chosen.varian_fitur}), WAPE={chosen.wape:.4f}')
        pd.concat(tables.values()).to_csv(OUT / 'tabel_hyperparameter.csv', index=False)
        comp.to_csv(OUT / 'perbandingan_model.csv', index=False)

        model_ext, feats_ext, params_ext, obj_ext, iter_ext = models['dengan_eksternal']
        groups, detail = group_importance(model_ext, feats_ext)
        groups.to_csv(OUT / 'kepentingan_fitur_kelompok.csv', index=False)
        detail.to_csv(OUT / 'kepentingan_fitur_detail.csv', index=False)
        ks_drift(train, test).to_csv(OUT / 'uji_drift_ks.csv', index=False)

        # galat per kategori dan per SKU (agregasi langsung, tanpa groupby.apply agar
        # tidak bergantung pada versi pandas)
        ev_tbl = test_eval.assign(
            galat_ma7=(test_eval['y'] - test_eval['pred_ma7']).abs(),
            galat_xgb=(test_eval['y'] - test_eval['pred_xgb_dengan_eksternal']).abs())
        by_cat = ev_tbl.groupby('kategori_produk', as_index=False).agg(
            jumlah_baris=('y', 'size'), penjualan_aktual=('y', 'sum'),
            galat_ma7=('galat_ma7', 'sum'), galat_xgb=('galat_xgb', 'sum'))
        by_cat['wape_ma7'] = by_cat['galat_ma7'] / by_cat['penjualan_aktual']
        by_cat['wape_xgb_dengan_eksternal'] = by_cat['galat_xgb'] / by_cat['penjualan_aktual']
        by_cat.drop(columns=['galat_ma7', 'galat_xgb']).to_csv(OUT / 'error_per_kategori.csv', index=False)

        by_sku = ev_tbl.groupby(['sku', 'nama_produk'], as_index=False).agg(
            penjualan_aktual=('y', 'sum'), mae_xgb=('galat_xgb', 'mean'), galat_xgb=('galat_xgb', 'sum'))
        # WAPE tidak terdefinisi untuk SKU yang tidak terjual sama sekali di periode uji:
        # dikosongkan, bukan dipaksa dengan pembagi 1, supaya tabel tidak memuat angka palsu
        by_sku['wape_xgb'] = np.where(by_sku['penjualan_aktual'] > 0,
                                      by_sku['galat_xgb'] / by_sku['penjualan_aktual'].replace(0, np.nan), np.nan)
        by_sku.drop(columns=['galat_xgb']).sort_values('wape_xgb', ascending=False, na_position='last').to_csv(
            OUT / 'error_per_sku.csv', index=False)

        # ----- uji ketahanan musiman -----
        stress_train = df[df.tanggal <= STRESS_TRAIN_END]
        stress_test = df[(df.tanggal >= STRESS_TEST_START) & (df.tanggal <= STRESS_TEST_END)].dropna(subset=['ma7_baseline']).copy()
        stress_test['pred_ma7'] = stress_test['ma7_baseline']
        stress_rows = []
        m = metrics(stress_test['y'], stress_test['pred_ma7'])
        m['wape_total_harian'] = wape_total_per_day(stress_test, 'pred_ma7')
        stress_rows.append({'nama_model': 'ma7_baseline_uji_musiman', 'varian_fitur': 'baseline', **m,
                            'jumlah_data_latih': 0, 'jumlah_data_uji': int(len(stress_test))})
        for label, key in (('tanpa_eksternal', 'pred_stress_tanpa'), ('dengan_eksternal', 'pred_stress_dengan')):
            features = models[label][1]
            # disetel ulang di dalam data latih uji musiman saja, supaya tidak memakai jendela
            # validasi uji utama yang letaknya sesudah periode uji musiman ini
            _, params, objective, n_iter = tune(stress_train, features, lambda s: None)
            model = make_model(params, objective, n_iter)
            model.fit(stress_train[features], stress_train['y'])
            stress_test[key] = np.clip(model.predict(stress_test[features]), 0, None)
            m = metrics(stress_test['y'], stress_test[key])
            m['wape_total_harian'] = wape_total_per_day(stress_test, key)
            stress_rows.append({'nama_model': 'xgboost_uji_musiman', 'varian_fitur': label, **m,
                                'jumlah_data_latih': int(len(stress_train)), 'jumlah_data_uji': int(len(stress_test))})
        stress_df = pd.DataFrame(stress_rows)
        stress_df.to_csv(OUT / 'uji_musiman.csv', index=False)
        for _, r in stress_df.iterrows():
            log(f'  uji musiman {r.nama_model}/{r.varian_fitur}: WAPE={r.wape:.4f} WAPE total harian={r.wape_total_harian:.4f}')

        log('uji signifikansi selisih antar model (bootstrap per tanggal, 2000 ulangan)')
        signif = uji_signifikansi(test_eval, [('ma7', 'xgb_tanpa_eksternal'),
                                              ('ma7', 'xgb_dengan_eksternal'),
                                              ('xgb_tanpa_eksternal', 'xgb_dengan_eksternal')])
        signif.to_csv(OUT / 'uji_signifikansi.csv', index=False)
        for _, r in signif.iterrows():
            tanda = 'BERARTI' if r.berarti else 'belum berarti'
            log(f'  {r.model_a} vs {r.model_b}: selisih WAPE {r.selisih_wape:+.4f} '
                f'[{r.batas_bawah_95:+.4f}, {r.batas_atas_95:+.4f}] {tanda}')

        log('backtest rolling-origin (hiperparameter tetap, 3 lipatan 60 hari)')
        backtest = rolling_origin(df, log)
        backtest.to_csv(OUT / 'backtest_rolling_origin.csv', index=False)
        make_plots(OUT, test_eval, comp, groups, stress_test, backtest)
        (OUT / 'models').mkdir(exist_ok=True)
        for label, (model, *_rest) in models.items():
            model.save_model(str(OUT / 'models' / f'xgb_{label}.json'))
        (OUT / 'ringkasan.json').write_text(json.dumps({
            'split_tanggal_akhir_latih': str(cut.date()), 'baris_latih': int(len(train)), 'baris_uji': int(len(test_eval)),
            'model_terpilih': {'nama_model': chosen.nama_model, 'varian_fitur': chosen.varian_fitur, 'wape': float(chosen.wape)},
            'hiperparameter': {k: {'params': v[2], 'objective': v[3], 'n_estimators': v[4]} for k, v in models.items()},
            'uji_signifikansi': signif.to_dict('records'),
            'backtest_rolling_origin': backtest.groupby('model').wape.agg(['min', 'max', 'mean']).round(4).to_dict('index'),
            'durasi_detik': round(time.time() - start, 1)}, indent=2, ensure_ascii=False))

        if write_db:
            write_results(engine, df, test_eval, stress_test, comp, stress_df, log_batch)
            from sqlalchemy import text
            with engine.begin() as c:
                c.execute(text("UPDATE dw.log_etl SET status='SUKSES',waktu_selesai=now(),baris_dibaca=:r,baris_dimuat=:l WHERE batch_id=:b"),
                          {'r': int(len(df)), 'l': int(len(test_eval)), 'b': log_batch})
        log(f'selesai dalam {time.time() - start:.0f} detik, keluaran di {OUT}')
        return comp, stress_df
    except Exception as exc:
        if write_db and log_batch:
            from sqlalchemy import text
            with engine.begin() as c:
                c.execute(text("UPDATE dw.log_etl SET status='GAGAL',waktu_selesai=now(),pesan_error=:e WHERE batch_id=:b"),
                          {'e': type(exc).__name__, 'b': log_batch})
        raise


def write_results(engine, df, test_eval, stress_test, comp, stress_df, batch):
    """Isi dw.fact_prediksi_penjualan dan dw.hasil_evaluasi_model (refresh penuh dalam satu transaksi)."""
    from sqlalchemy import text
    keys = pd.read_sql('SELECT p.sku, p.produk_key FROM dw.dim_produk p', engine)
    key_map = dict(zip(keys.sku, keys.produk_key))
    def frame(source, column, model_name):
        out = pd.DataFrame({'tanggal_key': source['tanggal'].dt.strftime('%Y%m%d').astype(int),
                            'produk_key': source['sku'].map(key_map), 'nama_model': model_name,
                            'aktual': source['y'].astype(int), 'prediksi': source[column].round(2)})
        return out
    parts = [frame(test_eval, 'pred_ma7', 'ma7_baseline'), frame(test_eval, 'pred_naive7', 'seasonal_naive_7'),
             frame(test_eval, 'pred_xgb_tanpa_eksternal', 'xgboost_tanpa_eksternal'),
             frame(test_eval, 'pred_xgb_dengan_eksternal', 'xgboost_dengan_eksternal'),
             frame(stress_test, 'pred_ma7', 'ma7_baseline_uji_musiman'),
             frame(stress_test, 'pred_stress_tanpa', 'xgboost_tanpa_eksternal_uji_musiman'),
             frame(stress_test, 'pred_stress_dengan', 'xgboost_dengan_eksternal_uji_musiman')]
    predictions = pd.concat(parts, ignore_index=True)
    if predictions['produk_key'].isna().any():
        raise ValueError('ML_UNMAPPED_SKU')
    evaluation = pd.concat([comp.assign(dipilih=comp['dipilih']), stress_df.assign(dipilih=False)], ignore_index=True)
    with engine.begin() as c:                      # satu transaksi: gagal berarti isi lama tetap utuh
        c.execute(text('DELETE FROM dw.fact_prediksi_penjualan'))
        c.execute(text('DELETE FROM dw.hasil_evaluasi_model'))
        predictions.to_sql('fact_prediksi_penjualan', c, schema='dw', if_exists='append', index=False, method='multi', chunksize=5000)
        evaluation[['nama_model', 'varian_fitur', 'mae', 'rmse', 'r2', 'wape', 'jumlah_data_latih', 'jumlah_data_uji', 'dipilih']].to_sql(
            'hasil_evaluasi_model', c, schema='dw', if_exists='append', index=False)


if __name__ == '__main__':
    run()
