"""Airflow 2.9.3: pipeline Olilacakes end to end sampai DWH dan data mart.

sync API -> ingestion -> transform -> quality gate -> dim produk -> muat DWH -> validasi -> latih model.
Jadwal harian 02:00 WITA, retry sekali setelah 5 menit, tanpa catchup.
"""
from datetime import timedelta
import os
from pathlib import Path
import sys

import pendulum
from airflow import DAG
from airflow.operators.python import PythonOperator

SOURCE = Path(__file__).resolve().parents[1] / 'src'
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))
import etl_tasks as t

retry_minutes = int(os.getenv('OLILACAKES_RETRY_DELAY_MINUTES', '5'))

with DAG(
    dag_id='olilacakes_pipeline',
    description='API -> MinIO -> staging -> clean -> quality gate -> DWH -> validasi -> model ML.',
    start_date=pendulum.datetime(2026, 1, 1, tz='Asia/Makassar'),
    schedule='0 2 * * *',
    catchup=False,
    max_active_runs=1,
    default_args={
        'owner': 'zavier',
        'retries': 1,
        'retry_delay': timedelta(minutes=retry_minutes),
        'on_failure_callback': t.on_failure,
        'on_retry_callback': t.on_retry,
        'on_success_callback': t.on_success,
    },
    tags=['olilacakes', 'etl', 'dwh', 'ml', 'uas'],
) as dag:
    def task(task_id, fn, minutes):
        return PythonOperator(task_id=task_id, python_callable=fn,
                              execution_timeout=timedelta(minutes=minutes), do_xcom_push=False)

    sync = task('sync_sumber_api', t.sync_sources, 15)
    ingest = task('ingestion_raw', t.ingest, 15)
    transform = task('transform_clean', t.transform, 20)
    gate = task('quality_gate', t.quality_gate, 5)
    dim_produk = task('muat_dim_produk', t.load_dim_produk, 5)
    dwh = task('muat_dwh', t.load_dwh, 15)
    validate = task('validasi_dwh', t.validate_dwh, 5)
    model = task('latih_model', t.train_model, 45)

    sync >> ingest >> transform >> gate >> dim_produk >> dwh >> validate >> model
