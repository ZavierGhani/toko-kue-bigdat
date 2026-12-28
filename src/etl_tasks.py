"""Task Airflow granular: sync API -> ingestion -> transform -> quality gate -> muat DWH -> validasi.

Setiap task menulis satu baris dw.log_etl (BERJALAN -> SUKSES/GAGAL) dengan kode error simbolik.
Tidak ada kredensial atau URL yang dicetak. Kegagalan API ditangani dengan fallback ke snapshot
terakhir bila cache lengkap; selain itu task gagal dan Airflow melakukan retry.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = logging.getLogger('olilacakes.tasks')
CONFIG = ROOT / 'data' / 'ingestion_sources.json'


def _engine():
    from transform_clean import engine_for_dwh
    return engine_for_dwh()


def _safe(exc):
    """Kode error aman dicetak: kode simbolik sendiri, atau pesan RAISE dari SQL kita."""
    from scheduled_pipeline import error_code
    code = error_code(exc)
    primary = getattr(getattr(exc, 'orig', exc), 'diag', None)
    message = getattr(primary, 'message_primary', None)
    if message and len(message) <= 160:
        return f'{code}: {message}'
    return code


@contextmanager
def logged(name):
    """Catat task ke dw.log_etl dan teruskan error (agar retry Airflow berjalan)."""
    from sqlalchemy import text
    engine = _engine()
    with engine.begin() as conn:
        # Tutup baris BERJALAN yang menggantung lebih dari enam jam. Baris seperti itu muncul kalau
        # proses dihentikan paksa, misalnya saat container kehabisan memori, sehingga tidak sempat
        # menulis status akhirnya. Tanpa ini laporan dan dashboard terus menyebut ada proses berjalan.
        conn.execute(text("""UPDATE dw.log_etl SET status='GAGAL', waktu_selesai=clock_timestamp(),
            pesan_error='PROSES_TERPUTUS' WHERE status='BERJALAN'
              AND waktu_mulai < now() - interval '6 hours'"""))
        conn.execute(text("""UPDATE staging.transform_run SET status='GAGAL', waktu_selesai=clock_timestamp(),
            summary=CAST('{"error_code":"PROSES_TERPUTUS"}' AS jsonb) WHERE status='BERJALAN'
              AND waktu_mulai < now() - interval '6 hours'"""))
        batch = conn.execute(text("INSERT INTO dw.log_etl(nama_proses,status) VALUES (:n,'BERJALAN') RETURNING batch_id"),
                             {'n': name}).scalar_one()
    info = {'batch_id': batch, 'read': None, 'loaded': None, 'flagged': 0, 'note': None}
    try:
        yield info
    except Exception as exc:
        code = _safe(exc)
        LOG.error('%s GAGAL %s', name, code)
        with engine.begin() as conn:
            conn.execute(text("UPDATE dw.log_etl SET status='GAGAL',waktu_selesai=clock_timestamp(),pesan_error=:e WHERE batch_id=:b"),
                         {'e': code[:500], 'b': batch})
        engine.dispose()
        raise RuntimeError(f'{name.upper()}_FAILED:{code}') from None
    with engine.begin() as conn:
        conn.execute(text("""UPDATE dw.log_etl SET status='SUKSES',waktu_selesai=clock_timestamp(),baris_dibaca=:r,
                             baris_dimuat=:l,baris_ditandai=:f,pesan_error=:n WHERE batch_id=:b"""),
                     {'r': info['read'], 'l': info['loaded'], 'f': info['flagged'], 'n': info['note'], 'b': batch})
    engine.dispose()
    LOG.info('%s SUKSES batch=%s', name, batch)


def _write(name, value):
    path = ROOT / 'logs' / 'pipeline' / f'{name}.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    value = dict(value, time=datetime.now(timezone.utc).isoformat())
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def _failing_fetch(url):
    from fetch_external_raw import SourceError
    raise SourceError('SIMULATED_API_FAILURE')


def sync_sources():
    """Ambil Open-Meteo + Nager.Date, arsipkan ke MinIO, aktifkan snapshot. Fallback bila API gagal."""
    from scheduled_pipeline import sync_sources as sync, make_client
    simulate = os.getenv('OLILACAKES_SIMULATE_API_FAILURE', '0') == '1'
    with logged('airflow_sync_sumber_api') as info:
        result = sync(ROOT, make_client(), fetch=_failing_fetch if simulate else None,
                      max_days=int(os.getenv('OLILACAKES_MAX_NEW_WEATHER_DAYS', '31')),
                      force_refresh=simulate)
        info['note'] = {'CSV_FALLBACK': 'API gagal; snapshot terakhir yang lengkap dipakai'}.get(result['mode'])
        info['flagged'] = int(result['mode'] == 'CSV_FALLBACK')
        _write('sync_sources', {'mode': result['mode'], 'failures': result.get('failures', [])})
        LOG.info('sync mode=%s', result['mode'])


def ingest():
    from ingest_raw import run
    with logged('airflow_ingestion_raw') as info:
        report = run(CONFIG)
        info['read'] = sum(f['read'] for f in report['files'])
        info['loaded'] = sum(f['loaded'] for f in report['files'])
        _write('ingest', {'ingestion_batch_id': report['batch_id']})


def transform():
    from transform_clean import database_transform
    with logged('airflow_transform_clean') as info:
        code = database_transform(CONFIG, ROOT / 'logs/transform/latest_report.json')
        if code != 0:
            raise ValueError('TRANSFORM_FAILED')


def quality_gate():
    """Quality gate antar tahap: snapshot clean sukses, 0 error, aturan bisnis dan neraca stok konsisten."""
    from sqlalchemy import text
    with logged('airflow_quality_gate') as info:
        engine = _engine()
        with engine.begin() as conn:
            state = conn.execute(text("""SELECT r.status,r.summary FROM staging.clean_snapshot s
                JOIN staging.transform_run r ON r.batch_id=s.batch_id WHERE s.singleton""")).mappings().one()
            if state['status'] != 'SUKSES' or state['summary'].get('errors') != 0:
                raise ValueError('QG_SNAPSHOT_NOT_SUCCESSFUL')
            checks = {
                'QG_BUSINESS_RULE': """SELECT count(*) FROM staging.staging_stok_clean
                    WHERE penjualan_pelanggan IS DISTINCT FROM terjual-jumlah_ditarik
                    OR flag_habis IS DISTINCT FROM (stok_akhir_sistem=0 AND jumlah_ditarik=0 AND penjualan_pelanggan>0)""",
                'QG_STOCK_BALANCE': """SELECT count(*) FROM staging.staging_stok_clean
                    WHERE stok_awal+masuk-terjual<>stok_akhir_sistem OR stok_akhir_sistem<0""",
                'QG_DUPLICATE_GRAIN': """SELECT count(*) FROM (SELECT 1 FROM staging.staging_stok_clean
                    GROUP BY tanggal,sku HAVING count(*)>1) d""",
                'QG_WEATHER_COVERAGE': """SELECT count(*) FROM (SELECT DISTINCT tanggal FROM staging.staging_stok_clean) s
                    LEFT JOIN staging.staging_cuaca_clean c USING (tanggal) WHERE c.tanggal IS NULL""",
                'QG_CALENDAR_COVERAGE': """SELECT count(*) FROM (SELECT DISTINCT tanggal FROM staging.staging_stok_clean) s
                    LEFT JOIN staging.staging_kalender_clean c USING (tanggal) WHERE c.tanggal IS NULL""",
            }
            for code, sql in checks.items():
                if conn.execute(text(sql)).scalar_one():
                    raise ValueError(code)
            info['read'] = info['loaded'] = conn.execute(text('SELECT count(*) FROM staging.staging_stok_clean')).scalar_one()
        engine.dispose()
        _write('quality_gate', {'status': 'LOLOS', 'checks': list(checks)})


def _run_sql_file(relative):
    """Jalankan satu berkas SQL (boleh berisi BEGIN/COMMIT sendiri) lewat koneksi autocommit."""
    engine = _engine()
    raw = engine.raw_connection()
    try:
        raw.autocommit = True
        sql = (ROOT / relative).read_text(encoding='utf-8-sig')
        with raw.cursor() as cur:
            cur.execute(sql)
    finally:
        raw.close()
        engine.dispose()


def load_dim_produk():
    with logged('airflow_load_dim_produk') as info:
        _run_sql_file('sql/12_load_dimensi_produk.sql')


def load_dwh():
    with logged('airflow_load_dwh') as info:
        _run_sql_file('sql/11_load_dwh.sql')


def validate_dwh():
    """Validasi pasca muat: baris fakta = clean, tidak ada orphan key, semua view mart terbaca."""
    from sqlalchemy import text
    with logged('airflow_validate_dwh') as info:
        engine = _engine()
        with engine.begin() as conn:
            one = lambda sql: conn.execute(text(sql)).scalar_one()
            if one('SELECT count(*) FROM dw.fact_stokharian') != one('SELECT count(*) FROM staging.staging_stok_clean'):
                raise ValueError('VAL_FACT_COUNT')
            if one("""SELECT count(*) FROM dw.fact_stokharian f LEFT JOIN dw.dim_tanggal t USING (tanggal_key)
                      LEFT JOIN dw.dim_produk p USING (produk_key) WHERE t.tanggal_key IS NULL OR p.produk_key IS NULL"""):
                raise ValueError('VAL_ORPHAN_KEY')
            if one('SELECT sum(penjualan_pelanggan) FROM dw.fact_stokharian') != one('SELECT sum(total_penjualan_pelanggan) FROM dw.fact_agregatproduk'):
                raise ValueError('VAL_WEEKLY_TOTAL')
            for view in [r[0] for r in conn.execute(text("SELECT table_name FROM information_schema.views WHERE table_schema='mart' ORDER BY 1"))]:
                n = one(f'SELECT count(*) FROM mart."{view}"')   # nama dari katalog, bukan input pengguna
                # Boleh kosong: kualitas data (bersih = kosong) dan hasil ML (belum dilatih pada instalasi baru).
                if n == 0 and view not in ('v_kualitas_data', 'v_riwayat_kualitas_data',
                                           'v_prediksi_vs_aktual', 'v_evaluasi_model'):
                    raise ValueError('VAL_EMPTY_MART_VIEW')
            info['read'] = info['loaded'] = one('SELECT count(*) FROM dw.fact_stokharian')
        engine.dispose()
        _write('validate_dwh', {'status': 'LOLOS', 'fact_stokharian': info['loaded']})


def train_model():
    """Latih ulang model sesudah DWH tervalidasi: baseline, XGBoost, evaluasi, lalu prediksi ke DWH.

    ml_pipeline mencatat prosesnya sendiri di dw.log_etl (ml_pipeline_v1) dan menulis tabel prediksi
    serta evaluasi dalam satu transaksi, jadi kalau pelatihan gagal hasil sebelumnya tetap utuh.
    Bisa dimatikan dengan OLILACAKES_TRAIN_ML=0, misalnya saat mesin sedang kekurangan memori.
    """
    if os.getenv('OLILACAKES_TRAIN_ML', '1') != '1':
        LOG.info('train_model dilewati: OLILACAKES_TRAIN_ML bukan 1')
        return
    import ml_pipeline
    ml_pipeline.run(log=LOG.info)
    _write('train_model', {'status': 'SUKSES'})


def callback_event(event, context):
    from scheduled_pipeline import callback_event as record
    record(event, context)


def on_failure(context): callback_event('FAILURE', context)
def on_retry(context): callback_event('RETRY', context)
def on_success(context): callback_event('SUCCESS', context)
