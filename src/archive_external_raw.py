"""Archive immutable API responses to MinIO. No database writes."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import time

ROOT=Path(__file__).resolve().parents[1]

def archive(root, client):
    root=Path(root)
    path=root/'data'/'external_raw'/'latest_fetch.json'
    report=json.loads(path.read_text(encoding='utf-8'))
    if not report.get('files'):raise ValueError('NO_RAW_FILES')
    results=[]
    for entry in report['files']:
        provider=entry['provider']
        if provider not in ['open_meteo','nager_date']:raise ValueError('UNKNOWN_PROVIDER')
        local=(root/'data'/entry['relative_path']).resolve()
        if not local.is_relative_to((root/'data'/'external_raw').resolve()):raise ValueError('RAW_PATH_OUTSIDE_FOLDER')
        blob=local.read_bytes();sha=hashlib.sha256(blob).hexdigest()
        if sha!=entry['sha256'] or len(blob)!=entry['size_bytes']:raise ValueError('RAW_HASH_MISMATCH')
        obj=f'olilacakes/external_api/{provider}/{sha}/response.json'
        if obj!=entry['raw_object']:raise ValueError('RAW_OBJECT_MISMATCH')
        # Content hash makes repeated writes point to identical bytes.
        for attempt in range(3):
            try:
                client.put_object('raw',obj,io.BytesIO(blob),len(blob),content_type='application/json',
                                  metadata={'sha256':sha,'source':provider,'validation':entry['validation']})
                stat=client.stat_object('raw',obj)
                if stat.size!=len(blob):raise ValueError('ARCHIVE_SIZE_MISMATCH')
                if stat.metadata.get('x-amz-meta-sha256')!=sha:raise ValueError('ARCHIVE_SHA_MISMATCH')
                break
            except ValueError:raise
            except Exception:
                if attempt==2:raise
                time.sleep(2*(attempt+1))
        results.append({'provider':provider,'bucket':'raw','object':obj,'sha256':sha,'validation':entry['validation']})
        print(provider,'RAW_ARCHIVED',obj)
    receipt={'status':'SUKSES','fetch_status':report['status'],'files':results,
             'scope':'Arsip raw API saja; staging, clean dan DWH tidak diubah.'}
    target=root/'data'/'external_raw'/'latest_archive.json'
    temp=target.with_suffix('.tmp');temp.write_text(json.dumps(receipt,indent=2),encoding='utf-8');temp.replace(target)
    print('API_RAW_ARCHIVE_OK - raw JSON tersimpan di MinIO; bukan bukti staging API selesai.')
    return receipt

def main():
    from minio import Minio
    import urllib3
    client=Minio(os.getenv('MINIO_ENDPOINT','minio:9000'),access_key=os.environ['MINIO_ROOT_USER'],
                 secret_key=os.environ['MINIO_ROOT_PASSWORD'],secure=os.getenv('MINIO_SECURE','false').lower()=='true',
                 http_client=urllib3.PoolManager(timeout=urllib3.Timeout(connect=10,read=60),retries=False))
    receipt=archive(ROOT,client)
    return 0 if receipt['fetch_status']=='SUKSES' else 2

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print('API_RAW_ARCHIVE_FAILED',type(exc).__name__)
        sys.exit(3)
