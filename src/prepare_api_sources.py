"""Pandas adapter: archived API JSON + CSV history -> candidate CSV snapshots.

Preparation and activation are separate. No network or database calls are made.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
import time

import pandas as pd
from fetch_external_raw import validate_weather, validate_holidays, OPEN_METEO_DAILY

ROOT=Path(__file__).resolve().parents[1]
METRICS=['tempmax','tempmin','humidity','precip','precip_hours']
WEATHER_COLUMNS=['datetime','name']+list(OPEN_METEO_DAILY.values())

def digest(blob):return hashlib.sha256(blob).hexdigest()

def data_path(root,relative):
    base=(Path(root)/'data').resolve()
    target=(base/relative).resolve()
    if not target.is_relative_to(base):raise ValueError('PATH_OUTSIDE_DATA')
    return target

def load_csv(path):
    return pd.read_csv(path,dtype=str,keep_default_na=False)

def dates(frame,column):
    if column not in frame:raise ValueError('DATE_COLUMN_MISSING')
    values=pd.to_datetime(frame[column],format='%Y-%m-%d',errors='raise')
    if values.isna().any():raise ValueError('DATE_MISSING')
    return values.dt.strftime('%Y-%m-%d')

def atomic_write(path,blob):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+'.tmp')
    temp.write_bytes(blob);temp.replace(path)

def immutable_csv(root,frame,name):
    blob=frame.to_csv(index=False,lineterminator='\n').encode('utf-8-sig')
    sha=digest(blob)
    relative=f'prepared_sources/api/{sha}/{name}.csv'
    path=data_path(root,relative)
    if path.exists():
        if path.read_bytes()!=blob:raise ValueError('SNAPSHOT_HASH_COLLISION')
    else:atomic_write(path,blob)
    return relative,sha

def archived_inputs(root):
    fetch=json.loads(data_path(root,'external_raw/latest_fetch.json').read_text(encoding='utf-8-sig'))
    receipt=json.loads(data_path(root,'external_raw/latest_archive.json').read_text(encoding='utf-8-sig'))
    if fetch.get('status')!='SUKSES' or receipt.get('status')!='SUKSES' or receipt.get('fetch_status')!='SUKSES':
        raise ValueError('API_FETCH_OR_ARCHIVE_NOT_SUCCESSFUL')
    archived={(e['provider'],e['sha256'],e['object']) for e in receipt.get('files',[]) if e.get('validation')=='SUKSES' and e.get('bucket')=='raw'}
    inputs=[];seen=set()
    for entry in fetch.get('files',[]):
        key=(entry['provider'],entry['sha256'],entry['raw_object'])
        if entry.get('validation')!='SUKSES' or key not in archived:raise ValueError('API_RAW_NOT_ARCHIVED')
        if key in seen:raise ValueError('DUPLICATE_RAW_ENTRY')
        seen.add(key)
        path=data_path(root,entry['relative_path'])
        if not path.is_relative_to(data_path(root,'external_raw')):raise ValueError('RAW_PATH_OUTSIDE_EXTERNAL_RAW')
        blob=path.read_bytes()
        if digest(blob)!=entry['sha256'] or len(blob)!=entry['size_bytes']:raise ValueError('RAW_JSON_HASH_MISMATCH')
        payload=json.loads(blob)
        if entry['provider']=='open_meteo':validate_weather(payload,entry['request']['start_date'],entry['request']['end_date'])
        elif entry['provider']=='nager_date':validate_holidays(payload,int(entry['request']['year']))
        else:raise ValueError('UNKNOWN_RAW_PROVIDER')
        inputs.append((entry,payload))
    if not inputs:raise ValueError('NO_API_INPUTS')
    return inputs

def prepare(root, config_override=None):
    root=Path(root);active=data_path(root,'ingestion_sources.json')
    original=active.read_bytes()
    config=copy.deepcopy(config_override) if config_override is not None else json.loads(original.decode('utf-8-sig'))
    items={e['source']:e for e in config['sources']}
    if len(config['sources'])!=4 or set(items)!={'stok','master_sku','cuaca','kalender'}:
        raise ValueError('EXPECTED_FOUR_SOURCES')
    stock=load_csv(data_path(root,items['stok']['path']))
    stock_dates=sorted(set(dates(stock,'Tanggal')))
    if not stock_dates:raise ValueError('EMPTY_STOCK')
    expected=pd.date_range(stock_dates[0],stock_dates[-1],freq='D').strftime('%Y-%m-%d').tolist()
    if stock_dates!=expected:raise ValueError('STOCK_DATE_GAPS')
    scope=set(stock_dates)
    inputs=archived_inputs(root)
    api_weather=[(e,p) for e,p in inputs if e['provider']=='open_meteo']
    api_holidays=[(e,p) for e,p in inputs if e['provider']=='nager_date']
    if not api_weather or not api_holidays:raise ValueError('BOTH_PROVIDERS_REQUIRED')

    # Cuaca dibangun dari respons API (Open-Meteo) saja; setiap baris menyimpan raw object asalnya.
    rows={}
    base=load_csv(data_path(root,items['cuaca']['path']))
    if set(WEATHER_COLUMNS+['weather_api_raw_object','weather_lineage_mode']).issubset(base.columns):
        base['datetime']=dates(base,'datetime')       # snapshot Open-Meteo sebelumnya dipertahankan
        for r in base.to_dict('records'):
            if r['datetime'] in scope:rows[r['datetime']]={c:r[c] for c in WEATHER_COLUMNS+['weather_api_raw_object','weather_lineage_mode']}
    fresh=set()
    for entry,payload in api_weather:
        daily=payload['daily']
        for i,d in enumerate(daily['time']):
            if d not in scope:continue
            if d in fresh:raise ValueError('API_WEATHER_DATE_CONFLICT')
            fresh.add(d)
            row={dst:str(round(float(daily[src][i]),2)) for src,dst in OPEN_METEO_DAILY.items()}  # skema clean memakai 2 desimal
            row.update(datetime=d,name='Banjarbaru, Indonesia',weather_api_raw_object=entry['raw_object'],
                       weather_lineage_mode='api')
            rows[d]=row
    if set(rows)!=scope:raise ValueError('WEATHER_COVERAGE_MISSING')
    weather=pd.DataFrame([rows[d] for d in stock_dates],columns=WEATHER_COLUMNS+['weather_api_raw_object','weather_lineage_mode'])
    updated=fresh
    numeric=weather[METRICS].apply(pd.to_numeric,errors='coerce')
    if numeric.isna().any().any():raise ValueError('WEATHER_COVERAGE_OR_NUMERIC')
    valid=((numeric.tempmin>=-100)&(numeric.tempmax<=100)&(numeric.tempmin<=numeric.tempmax)
           &numeric.humidity.between(0,100)&numeric.precip_hours.between(0,24)&numeric.precip.between(0,99999.99))
    if not valid.all():raise ValueError('WEATHER_RANGE')

    calendar=load_csv(data_path(root,items['kalender']['path']))
    calendar['tanggal']=dates(calendar,'tanggal')
    if calendar['tanggal'].duplicated().any() or set(calendar['tanggal'])!=scope:
        raise ValueError('CALENDAR_COVERAGE_OR_DUPLICATE')
    if not set(['is_libur_nasional','nama_libur','is_ramadhan','is_libur_sekolah']).issubset(calendar.columns):
        raise ValueError('CALENDAR_FIELDS')
    preserved=calendar.copy()
    if not calendar['is_libur_nasional'].isin(['0','1']).all():raise ValueError('OFFICIAL_HOLIDAY_FLAG')
    if not calendar['is_ramadhan'].isin(['0','1']).all():raise ValueError('RAMADHAN_FLAG')
    holiday_by_year={};years=set()
    for entry,payload in api_holidays:
        year=int(entry['request']['year'])
        if year in years:raise ValueError('DUPLICATE_HOLIDAY_YEAR')
        years.add(year)
        holiday_by_year[year]=(entry,{r['date'] for r in payload if r['global'] is True and 'Public' in r['types']})
    if not {int(d[:4]) for d in scope}.issubset(years):raise ValueError('NAGER_YEAR_COVERAGE')
    listed=[];objects=[];statuses=[];conflicts=[]
    for row in calendar.to_dict('records'):
        entry,api_dates=holiday_by_year[int(row['tanggal'][:4])]
        api=row['tanggal'] in api_dates;official=row['is_libur_nasional']=='1'
        if api and not official:conflicts.append(row['tanggal'])
        listed.append('1' if api else '0');objects.append(entry['raw_object'])
        statuses.append('api_and_official' if api and official else 'official_supplement' if official else 'not_national_holiday')
    if conflicts:raise ValueError('NAGER_OFFICIAL_DATE_CONFLICT')
    calendar['nager_listed']=listed
    calendar['nager_raw_object']=objects
    calendar['national_holiday_lineage']=statuses
    # No official date/name or school/Ramadan flag is changed by the API adapter.
    if not calendar[list(preserved.columns)].equals(preserved):
        # Re-running on an already adapted snapshot may update provenance only.
        protected=[c for c in preserved.columns if c not in ['nager_listed','nager_raw_object','national_holiday_lineage']]
        if not calendar[protected].equals(preserved[protected]):raise ValueError('CALENDAR_VALUES_CHANGED')

    weather_relative,weather_sha=immutable_csv(root,weather,'cuaca_api_dan_riwayat')
    calendar_relative,calendar_sha=immutable_csv(root,calendar,'kalender_api_dan_resmi')
    candidate=copy.deepcopy(config)
    raw_objects=sorted(e['raw_object'] for e,p in inputs)
    for item in candidate['sources']:
        if item['source']=='cuaca':
            item['path']=weather_relative
            item['reference']=json.dumps({'provider':'Open-Meteo Historical Weather API','mode':'API only (reanalysis)',
                                         'api_raw_objects':[e['raw_object'] for e,p in api_weather],
                                         'row_lineage':'weather_api_raw_object'},ensure_ascii=False)
        elif item['source']=='kalender':
            item['path']=calendar_relative
            item['reference']=json.dumps({'provider':'Nager.Date v3 + official government calendar',
                                         'api_raw_objects':[e['raw_object'] for e,p in api_holidays],
                                         'school':'partial; unknown stays NULL','ramadhan':'separate flag; not school holiday by default',
                                         'exam':'not used'},ensure_ascii=False)
    candidate_blob=json.dumps(candidate,ensure_ascii=False,indent=2).encode('utf-8')
    candidate_path=data_path(root,'ingestion_sources_api_candidate.json')
    atomic_write(candidate_path,candidate_blob)
    report={'status':'SIAP_BELUM_AKTIF','original_configuration_sha256':digest(original),
            'candidate_configuration_sha256':digest(candidate_blob),
            'rows':{'cuaca':len(weather),'kalender':len(calendar)},
            'weather_dates_refreshed_from_latest_api':len(updated),
            'weather_dates_with_api_lineage':int(weather['weather_api_raw_object'].ne('').sum()),
            'weather_dates_csv_only':0,
            'official_national_holiday_days':int(calendar['is_libur_nasional'].eq('1').sum()),
            'national_holiday_days_matched_api':int(calendar['national_holiday_lineage'].eq('api_and_official').sum()),
            'national_holiday_days_official_supplement':int(calendar['national_holiday_lineage'].eq('official_supplement').sum()),
            'ramadhan_days':int(calendar['is_ramadhan'].eq('1').sum()),
            'school_holiday_known_days':int(calendar['is_libur_sekolah'].eq('1').sum()),
            'school_holiday_unknown_days':int(calendar['is_libur_sekolah'].eq('').sum()),
            'weather_sha256':weather_sha,'calendar_sha256':calendar_sha,'raw_api_objects':raw_objects,
            'database_changed':False,'active_configuration_changed':False}
    atomic_write(data_path(root,'external_raw/source_adapter_report.json'),json.dumps(report,indent=2).encode())
    return report

def activate(root):
    root=Path(root);active=data_path(root,'ingestion_sources.json')
    candidate=data_path(root,'ingestion_sources_api_candidate.json').read_bytes()
    report_path=data_path(root,'external_raw/source_adapter_report.json')
    report=json.loads(report_path.read_text(encoding='utf-8'))
    if digest(candidate)!=report['candidate_configuration_sha256']:raise ValueError('CANDIDATE_CONFIG_CHANGED')
    current=active.read_bytes()
    if digest(current)==digest(candidate):return 'KONFIGURASI_API_SUDAH_AKTIF'
    if digest(current)!=report['original_configuration_sha256']:raise ValueError('ACTIVE_CONFIG_CHANGED_REVIEW_REQUIRED')
    expected={'cuaca':report['weather_sha256'],'kalender':report['calendar_sha256']}
    for item in json.loads(candidate)['sources']:
        path=data_path(root,item['path'])
        if item['source'] in expected and digest(path.read_bytes())!=expected[item['source']]:
            raise ValueError('CANDIDATE_CSV_CHANGED')
    backup=root/'_api_source_backups'/str(time.time_ns())/'ingestion_sources.json'
    atomic_write(backup,current)
    atomic_write(active,candidate)
    report['status']='KONFIGURASI_AKTIF_BELUM_INGESTION'
    report['active_configuration_changed']=True
    atomic_write(report_path,json.dumps(report,indent=2).encode())
    return 'API_SOURCE_CONFIG_ACTIVE - jalankan ingestion lalu transform; database belum diubah.'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--activate',action='store_true')
    args=parser.parse_args()
    if args.activate:print(activate(ROOT));return 0
    report=prepare(ROOT)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    print('API_SOURCE_PREPARE_OK - candidate siap; konfigurasi aktif dan database belum diubah.')
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        # Only own symbolic error codes are printed; no arbitrary exception URLs.
        value=str(exc)
        code=value if type(exc) is ValueError and value and all(c.isupper() or c=='_' for c in value) else type(exc).__name__
        print('API_SOURCE_PREPARE_FAILED',code)
        sys.exit(2)
