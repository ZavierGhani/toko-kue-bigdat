"""Scheduled API/raw/clean pipeline. Does not load DWH facts or train models."""
import argparse
import copy
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
WITA=timezone(timedelta(hours=8))
DAY_NAMES=['Senin','Selasa','Rabu','Kamis','Jumat','Sabtu','Minggu']
RAMADHAN={2025:('2025-03-01','2025-03-30'),2026:('2026-02-19','2026-03-20')}

def local_today():return datetime.now(WITA).date().isoformat()

def plan(root, today=None, max_days=31):
    # max_days membatasi refresh rutin; backfill pertama (cache kosong) boleh seluruh periode.
    import pandas as pd
    from prepare_api_sources import data_path,load_csv,dates,METRICS
    root=Path(root);today=today or local_today()
    if not 1<=max_days<=1000:raise ValueError('INVALID_API_DAY_LIMIT')
    config=json.loads(data_path(root,'ingestion_sources.json').read_text(encoding='utf-8-sig'))
    items={e['source']:e for e in config['sources']}
    if len(config['sources'])!=4 or set(items)!={'stok','master_sku','cuaca','kalender'}:raise ValueError('EXPECTED_FOUR_SOURCES')
    stock=load_csv(data_path(root,items['stok']['path']))
    required=sorted(set(dates(stock,'Tanggal')))
    if not required:raise ValueError('EMPTY_STOCK')
    if required!=pd.date_range(required[0],required[-1],freq='D').strftime('%Y-%m-%d').tolist():raise ValueError('STOCK_DATE_GAPS')
    if required[-1]>=today:raise ValueError('STOCK_PERIOD_CONTAINS_UNFINISHED_DAY')
    weather=load_csv(data_path(root,items['cuaca']['path']))
    weather['datetime']=dates(weather,'datetime')
    if weather['datetime'].duplicated().any():raise ValueError('WEATHER_CACHE_DUPLICATE')
    if set(METRICS).issubset(weather.columns):
        numbers=weather[METRICS].apply(pd.to_numeric,errors='coerce')
        valid=(numbers.notna().all(axis=1)&numbers.tempmin.ge(-100)&numbers.tempmax.le(100)
               &numbers.tempmin.le(numbers.tempmax)&numbers.humidity.between(0,100)
               &numbers.precip_hours.between(0,24)&numbers.precip.between(0,99999.99))
        available=set(weather.loc[valid,'datetime'])
    else:
        available=set()   # snapshot lama (skema Visual Crossing): seluruh periode diambil ulang dari Open-Meteo
    missing=sorted(set(required)-available)
    state_path=data_path(root,'external_raw/schedule_state.json')
    state=json.loads(state_path.read_text()) if state_path.exists() else {}
    refresh_latest=state.get('poll_date')!=today or state.get('latest_stock_date')!=required[-1]
    # Satu permintaan rentang (Open-Meteo mendukung rentang tanggal); 7 hari terakhir dipoll ulang tiap hari.
    jobs=sorted(set(missing+(required[-7:] if refresh_latest else [])))
    if len(jobs)>max_days and not missing:raise ValueError('API_BACKFILL_EXCEEDS_RUN_LIMIT')
    calendar=load_csv(data_path(root,items['kalender']['path']))
    calendar_dates=set(dates(calendar,'tanggal'))
    years=sorted({int(d[:4]) for d in required})
    if not set(years).issubset(RAMADHAN):raise ValueError('OFFICIAL_CALENDAR_YEAR_REQUIRES_UPDATE')
    fallback=(set(weather['datetime'])==set(required) and set(required).issubset(available)
              and calendar_dates==set(required))
    return {'period_start':required[0],'period_end':required[-1],'stock_days':len(required),
            'years':years,'weather_dates_missing':missing,'weather_dates_to_collect':jobs,
            'refresh_latest':refresh_latest,'poll_date':today,'max_weather_days_per_run':max_days,
            'complete_active_cache_for_fallback':fallback,
            'scope':'Follows dates in the latest stock CSV; does not invent new stock or pull all history daily.'}

def calendar_for_scope(root, config, info):
    """Extend known calendar years; unknown school holidays remain blank."""
    import pandas as pd
    from prepare_api_sources import data_path,load_csv,dates,immutable_csv
    root=Path(root);config=copy.deepcopy(config)
    item=next(e for e in config['sources'] if e['source']=='kalender')
    frame=load_csv(data_path(root,item['path']))
    frame['tanggal']=dates(frame,'tanggal')
    if frame['tanggal'].duplicated().any():raise ValueError('CALENDAR_DUPLICATE')
    required=pd.date_range(info['period_start'],info['period_end'],freq='D').strftime('%Y-%m-%d').tolist()
    if set(frame['tanggal'])==set(required):return config
    events=load_csv(data_path(root,'calendar_provenance/daftar_libur_dan_cuti_2025_2026.csv'))
    events['tanggal']=dates(events,'tanggal')
    for year in info['years']:
        count=len(events[(events['tanggal'].str.startswith(str(year)+'-'))&(events['jenis']=='libur_nasional')])
        if count!=17:raise ValueError('OFFICIAL_CALENDAR_YEAR_INCOMPLETE')
    by_date={d:g.to_dict('records') for d,g in events.groupby('tanggal')}
    existing={r['tanggal']:r for r in frame.to_dict('records')}
    columns=list(frame.columns)
    for col in ['is_ramadhan','is_cuti_bersama','nama_cuti_bersama','status_kalender_sekolah']:
        if col not in columns:columns.append(col)
    rows=[]
    for d in required:
        if d in existing:
            rows.append({c:existing[d].get(c,'') for c in columns});continue
        day=date.fromisoformat(d);year=day.year
        if year not in RAMADHAN:raise ValueError('RAMADHAN_YEAR_REQUIRES_UPDATE')
        holiday=[e for e in by_date.get(d,[]) if e['jenis']=='libur_nasional']
        leave=[e for e in by_date.get(d,[]) if e['jenis']=='cuti_bersama']
        row={c:'' for c in columns}
        row.update(tanggal=d,hari=DAY_NAMES[day.weekday()],is_weekend=str(int(day.weekday()>=5)),
                   is_libur_nasional=str(int(bool(holiday))),nama_libur='; '.join(e['nama'] for e in holiday),
                   is_cuti_bersama=str(int(bool(leave))),nama_cuti_bersama='; '.join(e['nama'] for e in leave),
                   is_ramadhan=str(int(RAMADHAN[year][0]<=d<=RAMADHAN[year][1])),
                   is_libur_sekolah='',status_kalender_sekolah='belum_terverifikasi',
                   sumber_kalender_nasional=f'skb{year}',
                   sumber_cuti_bersama=';'.join(e['source_id'] for e in leave) or f'skb{year}')
        rows.append(row)
    relative,sha=immutable_csv(root,pd.DataFrame(rows,columns=columns),'kalender_cakupan_stok')
    item['path']=relative
    return config

def pd_dates(start,end):
    import pandas as pd
    return pd.date_range(start,end,freq='D').strftime('%Y-%m-%d').tolist()


def sync_sources(root, client, today=None, fetch=None, max_days=31, force_refresh=False):
    from fetch_external_raw import collect,download,atomic_json
    from archive_external_raw import archive
    from prepare_api_sources import data_path,prepare,activate
    root=Path(root);info=plan(root,today,max_days)
    if force_refresh and not info['weather_dates_to_collect']:
        # Dipakai uji gagal API: tetap menghubungi API untuk 7 hari terakhir, supaya jalur
        # fallback benar-benar diuji walaupun data hari ini sudah pernah ditarik.
        stock_dates=pd_dates(info['period_start'],info['period_end'])
        info=dict(info,weather_dates_to_collect=stock_dates[-7:],refresh_latest=True)
    if not info['weather_dates_to_collect']:
        return {'mode':'CACHE','plan':info,'note':'No missing date and latest date already polled today.'}
    config=json.loads(data_path(root,'ingestion_sources.json').read_text(encoding='utf-8-sig'))
    scoped_config=calendar_for_scope(root,config,info)
    all_entries={};selected={};failures=[]
    jobs=info['weather_dates_to_collect']
    result=collect(root,jobs[0],jobs[-1],info['years'],refresh=info['refresh_latest'],fetch=fetch or download)
    failures.extend(result['failures'])
    for entry in result['files']:
        all_entries[entry['raw_object']]=entry
        identity=(entry['provider'],entry['request'].get('start_date',entry['request'].get('year')))
        selected[identity]=entry
    manifest={'status':'GAGAL' if failures else 'SUKSES','files':list(all_entries.values()),
              'failures':failures,'scope':'Scheduled raw API batch before source activation.'}
    atomic_json(data_path(root,'external_raw/latest_fetch.json'),manifest)
    if all_entries:archive(root,client)
    if failures:
        # Keep active configuration unchanged. Never pretend missing dates are filled.
        if not info['complete_active_cache_for_fallback']:raise ValueError('API_FAILED_AND_CACHE_INCOMPLETE')
        return {'mode':'CSV_FALLBACK','plan':info,'failures':failures,
                'note':'Using complete previously active snapshot; API was not refreshed. No source activation.'}
    manifest['files']=list(selected.values())
    manifest['scope']='Selected latest response per provider/date/year; all received raw bodies were archived.'
    atomic_json(data_path(root,'external_raw/latest_fetch.json'),manifest)
    adapter=prepare(root,config_override=scoped_config)
    activation=activate(root)
    atomic_json(data_path(root,'external_raw/schedule_state.json'),
                {'poll_date':info['poll_date'],'latest_stock_date':info['period_end']})
    return {'mode':'API','plan':info,'adapter':adapter,'activation':activation}

def make_client():
    from minio import Minio
    import urllib3
    return Minio(os.getenv('MINIO_ENDPOINT','minio:9000'),access_key=os.environ['MINIO_ROOT_USER'],
                 secret_key=os.environ['MINIO_ROOT_PASSWORD'],secure=os.getenv('MINIO_SECURE','false').lower()=='true',
                 http_client=urllib3.PoolManager(timeout=urllib3.Timeout(connect=10,read=60),retries=False))

def error_code(exc):
    value=str(getattr(exc,'code',str(exc)))
    if (type(exc) is ValueError or type(exc).__name__=='SourceError') and value and len(value)<=100 and all(c.isupper() or c.isdigit() or c=='_' for c in value):return value
    return type(exc).__name__

def run_pipeline():
    from sqlalchemy import text
    from ingest_raw import run as ingest
    from transform_clean import database_transform,engine_for_dwh
    from fetch_external_raw import atomic_json
    root=ROOT;engine=engine_for_dwh();lock=None;locked=False;batch=None
    report={'status':'BERJALAN','scope':'RAW_TO_CLEAN_ONLY; DWH facts and ML not loaded.',
            'started_at':datetime.now(timezone.utc).isoformat()}
    try:
        lock=engine.connect()
        locked=lock.execute(text('SELECT pg_try_advisory_lock(1753202602)')).scalar_one()
        if not locked:raise ValueError('PIPELINE_ALREADY_RUNNING')
        with engine.begin() as conn:
            batch=conn.execute(text("INSERT INTO dw.log_etl(nama_proses,status) VALUES ('airflow_raw_to_clean_v1','BERJALAN') RETURNING batch_id")).scalar_one()
        report['batch_id']=batch
        budget=int(os.getenv('OLILACAKES_MAX_NEW_WEATHER_DAYS','31'))
        report['source_sync']=sync_sources(root,make_client(),max_days=budget)
        config=root/'data/ingestion_sources.json'
        ingestion=ingest(config)
        report['ingestion_batch_id']=ingestion['batch_id']
        code=database_transform(config,root/'logs/transform/latest_report.json')
        report['transform_return_code']=code
        if code!=0:raise ValueError('PIPELINE_TRANSFORM_FAILED')
        with engine.begin() as conn:
            state=conn.execute(text('''SELECT r.batch_id,r.status,r.summary FROM staging.clean_snapshot s
              JOIN staging.transform_run r ON r.batch_id=s.batch_id WHERE s.singleton''')).mappings().one()
            if state['status']!='SUKSES' or state['summary'].get('errors')!=0:raise ValueError('CLEAN_SNAPSHOT_NOT_SUCCESSFUL')
            incorrect=conn.execute(text('''SELECT count(*) FROM staging.staging_stok_clean
              WHERE penjualan_pelanggan IS DISTINCT FROM terjual-jumlah_ditarik
              OR flag_habis IS DISTINCT FROM (stok_akhir_sistem=0 AND jumlah_ditarik=0 AND penjualan_pelanggan>0)''')).scalar_one()
            if incorrect:raise ValueError('CLEAN_BUSINESS_RULE_MISMATCH')
            report['transform_batch_id']=state['batch_id']
            report['rows_clean']=state['summary']['rows_clean']
            report['status']='SUKSES'
            fallback=report['source_sync']['mode']=='CSV_FALLBACK'
            conn.execute(text('''UPDATE dw.log_etl SET status='SUKSES',waktu_selesai=now(),
              baris_dibaca=:rows,baris_dimuat=:rows,baris_ditandai=:marked,pesan_error=:note WHERE batch_id=:batch'''),
              {'rows':sum(report['rows_clean'].values()),'marked':int(fallback),
               'note':'CSV_FALLBACK: complete cache used; API not refreshed' if fallback else None,'batch':batch})
        report['finished_at']=datetime.now(timezone.utc).isoformat()
        atomic_json(root/'logs/pipeline/latest_run.json',report)
        atomic_json(root/f'logs/pipeline/runs/{batch}.json',report)
        print('RAW_TO_CLEAN_PIPELINE_OK',json.dumps({'batch_id':batch,'mode':report['source_sync']['mode'],'rows_clean':report['rows_clean']}))
        return report
    except Exception as exc:
        code=error_code(exc);report.update(status='GAGAL',error_code=code,finished_at=datetime.now(timezone.utc).isoformat())
        if batch is not None:
            with engine.begin() as conn:
                conn.execute(text("UPDATE dw.log_etl SET status='GAGAL',waktu_selesai=now(),pesan_error=:code WHERE batch_id=:batch AND status='BERJALAN'"),{'code':code,'batch':batch})
        atomic_json(root/'logs/pipeline/latest_run.json',report)
        if batch is not None:atomic_json(root/f'logs/pipeline/runs/{batch}.json',report)
        raise RuntimeError('RAW_TO_CLEAN_FAILED:'+code) from None
    finally:
        if lock is not None:
            if locked:
                try:lock.execute(text('SELECT pg_advisory_unlock(1753202602)'))
                except Exception:lock.invalidate()
            lock.close()
        engine.dispose()

def callback_event(event,context):
    # Local audit only: does not send email/Slack or expose exception contents.
    instance=context.get('task_instance') or context.get('ti')
    record={'event':event,'time':datetime.now(timezone.utc).isoformat(),
            'dag_id':getattr(instance,'dag_id',None),'task_id':getattr(instance,'task_id',None),
            'run_id':getattr(instance,'run_id',None),'try_number':getattr(instance,'try_number',None)}
    path=ROOT/'logs/pipeline/callback_events.jsonl';path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a',encoding='utf-8') as f:f.write(json.dumps(record)+'\n')
    print('PIPELINE_CALLBACK',json.dumps(record))

def on_failure(context):callback_event('FAILURE',context)
def on_retry(context):callback_event('RETRY',context)
def on_success(context):callback_event('SUCCESS',context)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run',action='store_true');args=parser.parse_args()
    try:
        if args.run:run_pipeline()
        else:print(json.dumps(plan(ROOT,max_days=int(os.getenv('OLILACAKES_MAX_NEW_WEATHER_DAYS','31'))),indent=2))
    except Exception as exc:
        print('SCHEDULED_PIPELINE_FAILED',error_code(exc));sys.exit(2)
