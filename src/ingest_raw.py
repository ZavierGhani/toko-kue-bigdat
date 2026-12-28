"""CSV -> immutable-by-content MinIO raw objects -> PostgreSQL raw staging.

This step preserves source strings. It does NOT clean, infer missing school
flags, load facts, train a model, or certify data as business-ready.
"""
import argparse
import csv
import hashlib
import io
import json
import logging
import os
from pathlib import Path
import time

LOG = logging.getLogger('olilacakes.ingestion')
STOCK = {k.lower(): k for k in ['ID_Record','Tanggal','SKU','Nama_Produk',
 'Stok_Awal','Masuk','Terjual','Stok_Akhir_Sistem','Satuan',
 'Stok_Akhir_Manual','Ada_Centang','Jumlah_Ditarik']}
MASTER = {k.lower(): k for k in ['SKU','Nama_Produk','Kategori_Produk',
 'Ukuran_Varian','Daya_tahan','Harga_jual','Lokasi_Simpan','Batas_simpan_hari']}
WEATHER = {k:k for k in ['datetime','tempmax','tempmin','feelslikemax',
 'feelslikemin','humidity','precip','precip_hours','windgust','windspeed',
 'winddir','cloudcover']}
WEATHER['name_lokasi']='name'
CALENDAR = {k:k for k in ['tanggal','hari','is_weekend','is_libur_nasional',
 'nama_libur','is_masa_ujian','jenis_ujian','is_libur_sekolah',
 'is_cuti_bersama','nama_cuti_bersama','status_kalender_sekolah']}
SPECS = {'stok':('staging_stok_raw',STOCK),
 'master_sku':('staging_master_sku_raw',MASTER),
 'cuaca':('staging_cuaca_raw',WEATHER),
 'kalender':('staging_kalender_raw',CALENDAR)}

def read_csv_bytes(blob, mapping):
    """Validate file shape; do not coerce or discard business values."""
    stream=io.StringIO(blob.decode('utf-8-sig'),newline='')
    reader=csv.DictReader(stream,strict=True)
    headers=reader.fieldnames or []
    if len(headers)!=len(set(headers)):
        raise ValueError('DUPLICATE_HEADER')
    missing=set(mapping.values())-set(headers)
    if missing:
        raise ValueError('MISSING_COLUMNS: '+','.join(sorted(missing)))
    records=[]
    for record_no,row in enumerate(reader,start=2):
        if None in row or any(v is None for v in row.values()):
            raise ValueError(f'INVALID_FIELD_COUNT record={record_no}')
        records.append((record_no,row))
    if not records:
        raise ValueError('EMPTY_DATA_FILE')
    return records

def fingerprint(blob):
    return hashlib.sha256(blob).hexdigest()

def retry(fn, exceptions, attempts=3):
    for attempt in range(1,attempts+1):
        try:
            return fn()
        except exceptions as exc:
            # Do not print connections, URLs, or credentials in exceptions.
            LOG.warning('retry attempt=%s/%s error_type=%s',attempt,attempts,type(exc).__name__)
            if attempt==attempts:
                raise
            time.sleep(attempt*2)

def config_sources(config_path):
    cfg=json.loads(Path(config_path).read_text(encoding='utf-8-sig'))
    sources=cfg['sources']
    if len({x['source'] for x in sources})!=len(sources):
        raise ValueError('DUPLICATE_SOURCE_CONFIG')
    if {x['source'] for x in sources}!=set(SPECS):
        raise ValueError('CONFIG_MUST_CONTAIN_FOUR_SOURCES')
    for item in sources:
        path=(Path(config_path).parent/item['path']).resolve()
        yield item,path

def dry_run(config_path):
    report=[]
    for item,path in config_sources(config_path):
        blob=path.read_bytes()
        records=read_csv_bytes(blob,SPECS[item['source']][1])
        report.append({'source':item['source'],'filename':path.name,
          'rows':len(records),'size_bytes':len(blob),'sha256':fingerprint(blob)})
    return report

def connect_services():
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL
    from minio import Minio
    import urllib3
    url=URL.create('postgresql+psycopg2',username=os.environ['DWH_USER'],
      password=os.environ['DWH_PASSWORD'],host=os.getenv('DWH_HOST','dwh-db'),
      port=int(os.getenv('DWH_PORT','5432')),database=os.environ['DWH_DB'])
    engine=create_engine(url,pool_pre_ping=True,connect_args={'connect_timeout':10})
    client=Minio(os.getenv('MINIO_ENDPOINT','minio:9000'),
      access_key=os.environ['MINIO_ROOT_USER'],secret_key=os.environ['MINIO_ROOT_PASSWORD'],
      secure=os.getenv('MINIO_SECURE','false').lower()=='true',
      http_client=urllib3.PoolManager(timeout=urllib3.Timeout(connect=10,read=60),retries=False))
    return engine,client

def ingest_file(engine,client,item,path,batch_id):
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError
    from minio.error import S3Error
    import urllib3
    source=item['source']; table,mapping=SPECS[source]
    blob=path.read_bytes(); sha=fingerprint(blob)
    # Same bytes always map to same raw location, regardless of local filename.
    object_name=f'olilacakes/{source}/{sha}/source.csv'
    bucket='raw'
    retry(lambda:client.put_object(bucket,object_name,io.BytesIO(blob),len(blob),
      content_type='text/csv',metadata={'sha256':sha,'source':source}),
      (S3Error,urllib3.exceptions.HTTPError,OSError))
    # MinIO raw survives all later parsing/database failures.
    params={'s':source,'sha':sha,'name':path.name,'size':len(blob),
      'obj':object_name,'ref':item.get('reference',''),'batch':batch_id}
    def manifest():
        with engine.begin() as c:
            return c.execute(text('''INSERT INTO staging.ingestion_file
              (sumber,sha256,nama_file,ukuran_bytes,raw_bucket,raw_object,
               source_reference,batch_id,status)
              VALUES (:s,:sha,:name,:size,'raw',:obj,:ref,:batch,'RAW_TERSIMPAN')
              ON CONFLICT(sumber,sha256) DO UPDATE SET nama_file=EXCLUDED.nama_file
              RETURNING file_id'''),params).scalar_one()
    file_id=retry(manifest,(OperationalError,))
    try:
        records=read_csv_bytes(blob,mapping)
        columns=list(mapping)+['batch_id','nama_file','nomor_baris_file',
          'ingestion_file_id','source_payload','source_sha256','raw_object']
        values=['CAST(:source_payload AS jsonb)' if k=='source_payload' else ':'+k for k in columns]
        statement=text(f"INSERT INTO staging.{table} ({','.join(columns)}) VALUES ({','.join(values)})")
        def load():
            with engine.begin() as c:
                # Lock serializes concurrent runs of the same file, including Airflow retries.
                row=c.execute(text('SELECT status,jumlah_baris FROM staging.ingestion_file WHERE file_id=:f FOR UPDATE'),{'f':file_id}).mappings().one()
                if row['status']=='SUKSES':
                    count=c.execute(text(f'SELECT count(*) FROM staging.{table} WHERE ingestion_file_id=:f'),{'f':file_id}).scalar_one()
                    if count!=row['jumlah_baris']:
                        raise ValueError('STAGING_COUNT_MISMATCH')
                    return 0,len(records),'SKIP_IDENTIK'
                # Only removes incomplete rows belonging to this exact file identity.
                c.execute(text(f'DELETE FROM staging.{table} WHERE ingestion_file_id=:f'),{'f':file_id})
                chunk=[]
                for no,payload in records:
                    out={dst:payload[src] for dst,src in mapping.items()}
                    out.update(batch_id=batch_id,nama_file=path.name,nomor_baris_file=no,
                      ingestion_file_id=file_id,source_payload=json.dumps(payload,ensure_ascii=False),
                      source_sha256=sha,raw_object=object_name)
                    chunk.append(out)
                    if len(chunk)==1000:
                        c.execute(statement,chunk);chunk=[]
                if chunk:c.execute(statement,chunk)
                c.execute(text('''UPDATE staging.ingestion_file SET status='SUKSES',
                  jumlah_baris=:n,batch_id=:b,pesan_error=NULL,waktu_selesai=now()
                  WHERE file_id=:f'''),{'n':len(records),'b':batch_id,'f':file_id})
                return len(records),len(records),'SUKSES'
        loaded,read,status=retry(load,(OperationalError,))
        return {'source':source,'read':read,'loaded':loaded,'status':status,'sha256':sha,'raw_object':object_name}
    except Exception as exc:
        # Best effort error manifest; the file itself remains available in raw.
        try:
            with engine.begin() as c:
                c.execute(text("UPDATE staging.ingestion_file SET status='GAGAL',pesan_error=:e,waktu_selesai=now() WHERE file_id=:f AND status<>'SUKSES'"),
                  {'e':type(exc).__name__,'f':file_id})
        except Exception:
            LOG.error('could_not_update_failure_manifest source=%s',source)
        raise

def run(config_path):
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError
    engine,client=connect_services()
    def start():
        with engine.begin() as c:
            # Fail clearly before source uploads if migration has not been applied.
            c.execute(text('SELECT 1 FROM staging.ingestion_file LIMIT 0'))
            return c.execute(text("INSERT INTO dw.log_etl(nama_proses,status) VALUES ('ingestion_raw_v1','BERJALAN') RETURNING batch_id")).scalar_one()
    batch=retry(start,(OperationalError,));results=[];failures=[]
    try:
        for item,path in config_sources(config_path):
            try:
                result=ingest_file(engine,client,item,path,batch)
                results.append(result)
                LOG.info('source=%s status=%s read=%s loaded=%s',result['source'],result['status'],result['read'],result['loaded'])
            except Exception as exc:
                failures.append({'source':item['source'],'error_type':type(exc).__name__})
                LOG.error('source=%s status=GAGAL error_type=%s',item['source'],type(exc).__name__)
    except Exception as exc:
        failures.append({'source':'config','error_type':type(exc).__name__})
    status='SUKSES' if not failures else 'SEBAGIAN' if results else 'GAGAL'
    with engine.begin() as c:
        c.execute(text('''UPDATE dw.log_etl SET status=:s,waktu_selesai=now(),
          baris_dibaca=:r,baris_dimuat=:l,baris_ditandai=0,pesan_error=:e
          WHERE batch_id=:b'''),{'s':status,'r':sum(x['read'] for x in results),
          'l':sum(x['loaded'] for x in results),'e':json.dumps(failures) if failures else None,'b':batch})
    report={'batch_id':batch,'status':status,'files':results,'failures':failures}
    print(json.dumps(report,ensure_ascii=False))
    if failures: raise RuntimeError('INGESTION_FAILED_CHECK_LOGS')
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',default='/opt/airflow/data/ingestion_sources.json')
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args()
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    try:
        if args.dry_run: print(json.dumps({'dry_run':True,'files':dry_run(args.config)},ensure_ascii=False,indent=2))
        else:run(args.config)
    except Exception as exc:
        LOG.error('ingestion stopped error_type=%s',type(exc).__name__)
        raise SystemExit(1)
