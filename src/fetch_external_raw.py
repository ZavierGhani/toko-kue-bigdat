"""Fetch original API responses; does not activate or change any dataset."""
import argparse
from datetime import date, datetime, timezone, timedelta
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
WEATHER_FIELDS = ['tempmax','tempmin','humidity','precip','precip_hours']
# Nama variabel harian Open-Meteo Historical Weather API -> nama kolom internal.
OPEN_METEO_DAILY = {
    'temperature_2m_max':'tempmax','temperature_2m_min':'tempmin',
    'relative_humidity_2m_mean':'humidity','precipitation_sum':'precip',
    'precipitation_hours':'precip_hours','apparent_temperature_max':'feelslikemax',
    'apparent_temperature_min':'feelslikemin','wind_speed_10m_max':'windspeed',
    'wind_gusts_10m_max':'windgust','wind_direction_10m_dominant':'winddir',
    'cloud_cover_mean':'cloudcover'}
OPEN_METEO_URL = 'https://archive-api.open-meteo.com/v1/archive'
LATITUDE, LONGITUDE = -3.4459, 114.8100   # Banjarbaru, Kalimantan Selatan

class SourceError(Exception):
    def __init__(self, code):
        self.code=code
        super().__init__(code)

def download(url, attempts=3):
    for attempt in range(attempts):
        try:
            with urlopen(url,timeout=30) as response:
                return response.read()
        except HTTPError as exc:
            # Never print an exception or request URL: it could contain the key.
            if exc.code<500 or attempt==attempts-1:
                raise SourceError('HTTP_'+str(exc.code)) from None
        except (URLError,TimeoutError,OSError):
            if attempt==attempts-1:raise SourceError('NETWORK_FAILED') from None
        time.sleep(2*(attempt+1))

def validate_weather(payload, start_date, end_date):
    """Validasi respons Open-Meteo (rentang tanggal, satu permintaan)."""
    import pandas as pd
    if not isinstance(payload,dict):raise SourceError('WEATHER_NOT_OBJECT')
    if payload.get('timezone')!='Asia/Makassar':raise SourceError('WEATHER_TIMEZONE')
    daily=payload.get('daily')
    if not isinstance(daily,dict) or 'time' not in daily:raise SourceError('WEATHER_DAILY_MISSING')
    expected=pd.date_range(start_date,end_date,freq='D').strftime('%Y-%m-%d').tolist()
    if daily['time']!=expected:raise SourceError('WEATHER_DATE_RANGE')
    if not set(OPEN_METEO_DAILY).issubset(daily):raise SourceError('WEATHER_FIELDS')
    frame=pd.DataFrame({OPEN_METEO_DAILY[k]:daily[k] for k in OPEN_METEO_DAILY})
    try:values=frame.apply(pd.to_numeric,errors='raise')
    except (ValueError,TypeError):raise SourceError('WEATHER_NUMERIC') from None
    if values[WEATHER_FIELDS].isna().any().any():raise SourceError('WEATHER_MISSING')
    if not ((values.tempmin>=-100)&(values.tempmin<=values.tempmax)&(values.tempmax<=100)).all():
        raise SourceError('WEATHER_TEMPERATURE')
    if not (values.humidity.between(0,100).all() and values.precip_hours.between(0,24).all()
            and values.precip.between(0,99999.99).all()):
        raise SourceError('WEATHER_RANGE')
    return {'records':len(frame),'timezone':payload.get('timezone'),
            'latitude':payload.get('latitude'),'longitude':payload.get('longitude'),
            'units':payload.get('daily_units'),'source':'Open-Meteo Historical Weather API (reanalysis)'}

def validate_holidays(payload, year):
    if not isinstance(payload,list) or not payload:raise SourceError('HOLIDAY_EMPTY_OR_NOT_LIST')
    seen=set()
    for row in payload:
        if not isinstance(row,dict) or row.get('countryCode')!='ID':raise SourceError('HOLIDAY_COUNTRY')
        try:d=date.fromisoformat(row['date'])
        except (KeyError,ValueError,TypeError):raise SourceError('HOLIDAY_DATE') from None
        if d.year!=year:raise SourceError('HOLIDAY_YEAR')
        if not isinstance(row.get('global'),bool) or not isinstance(row.get('types'),list):
            raise SourceError('HOLIDAY_V3_SCHEMA')
        if not (row.get('localName') or row.get('name')):raise SourceError('HOLIDAY_NAME')
        key=(row['date'],row.get('localName') or row.get('name'),tuple(row.get('counties') or []))
        if key in seen:raise SourceError('HOLIDAY_DUPLICATE')
        seen.add(key)
    return {'records':len(payload),'country':'ID','year':year,'api_version':3,
            'limitation':'Nager bukan kalender lengkap Indonesia; rekonsiliasi pemerintah diperlukan.'}

def atomic_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    temp.replace(path)

def collect(root, start_date, end_date, years, refresh=False, fetch=download):
    root=Path(root)
    d=date.fromisoformat(end_date)
    if date.fromisoformat(start_date)>d:raise SourceError('WEATHER_RANGE_REVERSED')
    today=datetime.now(timezone(timedelta(hours=8))).date()
    if d>=today:raise SourceError('HISTORY_DATE_MUST_BE_BEFORE_TODAY')
    params={'latitude':LATITUDE,'longitude':LONGITUDE,'start_date':start_date,'end_date':end_date,
            'daily':','.join(OPEN_METEO_DAILY),'timezone':'Asia/Makassar'}
    jobs=[('open_meteo',OPEN_METEO_URL+'?'+urlencode(params),
           {'location':'Banjarbaru,Indonesia',**params},
           lambda p:validate_weather(p,start_date,end_date))]
    for year in sorted(set(years)):
        jobs.append(('nager_date',f'https://date.nager.at/api/v3/PublicHolidays/{year}/ID',
                     {'country':'ID','year':year,'api_version':3},
                     lambda p,y=year:validate_holidays(p,y)))
    folder=root/'data'/'external_raw'
    index_path=folder/'cache_index.json'
    index=json.loads(index_path.read_text(encoding='utf-8')) if index_path.exists() else {}
    report={'status':'BERJALAN','files':[],'failures':[],
            'created_at':datetime.now(timezone.utc).isoformat(),
            'scope':'API raw saja; config, CSV aktif, staging, clean dan DWH tidak diubah.'}
    for provider,url,request,validator in jobs:
        identity=provider+':'+hashlib.sha256(json.dumps(request,sort_keys=True).encode()).hexdigest()
        entry=None
        try:
            cached=index.get(identity)
            blob=None
            if cached and not refresh:
                candidate=(root/'data'/cached['relative_path']).resolve()
                allowed=(root/'data'/'external_raw').resolve()
                if candidate.is_relative_to(allowed) and candidate.is_file():
                    saved=candidate.read_bytes()
                    if hashlib.sha256(saved).hexdigest()==cached['sha256']:blob=saved
            from_cache=blob is not None
            if blob is None:blob=fetch(url)
            sha=hashlib.sha256(blob).hexdigest()
            path=folder/provider/(sha+'.json')
            path.parent.mkdir(parents=True,exist_ok=True)
            if not path.exists():
                with path.open('xb') as f:f.write(blob)
            if path.read_bytes()!=blob:raise SourceError('LOCAL_RAW_HASH_COLLISION')
            entry={'provider':provider,'request':request,'sha256':sha,'size_bytes':len(blob),
                   'relative_path':path.relative_to(root/'data').as_posix(),
                   'raw_object':f'olilacakes/external_api/{provider}/{sha}/response.json',
                   'fetch_mode':'CACHE' if from_cache else 'API','validation':'GAGAL'}
            report['files'].append(entry)
            try:payload=json.loads(blob)
            except (ValueError,UnicodeError):raise SourceError('RESPONSE_NOT_JSON') from None
            entry['summary']=validator(payload)
            entry['validation']='SUKSES'
            index[identity]={k:entry[k] for k in ['relative_path','sha256']}
            print(provider,entry['fetch_mode'],'VALID',entry['summary']['records'],'records')
        except Exception as exc:
            code=exc.code if isinstance(exc,SourceError) else type(exc).__name__
            report['failures'].append({'provider':provider,'request':request,'error_code':code})
            if entry:entry['error_code']=code
            print(provider,'GAGAL',code)
    report['status']='GAGAL' if report['failures'] else 'SUKSES'
    atomic_json(index_path,index)
    atomic_json(folder/'latest_fetch.json',report)
    return report

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--start',required=True)
    parser.add_argument('--end',required=True)
    parser.add_argument('--years',nargs='+',type=int,default=[2025,2026])
    parser.add_argument('--refresh',action='store_true',help='Ambil ulang dan gunakan kuota meskipun cache ada.')
    args=parser.parse_args()
    report=collect(ROOT,args.start,args.end,args.years,args.refresh)
    if report['status']!='SUKSES':return 2
    print('API_RAW_FETCH_OK - respons asli tersimpan lokal; belum diunggah ke MinIO.')
    print('Manifest: data/external_raw/latest_fetch.json')
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print('API_RAW_FETCH_FAILED',exc.code if isinstance(exc,SourceError) else type(exc).__name__)
        sys.exit(3)
