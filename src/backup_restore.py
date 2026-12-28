"""Unggah/ambil backup DWH ke MinIO (bucket 'backup') dengan verifikasi checksum SHA-256.

Pemakaian (di dalam container airflow):
  python backup_restore.py upload <berkas.dump> [<berkas.counts.txt>]
  python backup_restore.py fetch-latest <folder_tujuan>
  python backup_restore.py list
Tidak mencetak kredensial. Kode keluar 0 = sukses.
"""
import hashlib
import os
from pathlib import Path
import sys

BUCKET = 'backup'
PREFIX = 'olilacakes/dwh/'


def client():
    from minio import Minio
    return Minio(os.getenv('MINIO_ENDPOINT', 'minio:9000'), access_key=os.environ['MINIO_ROOT_USER'],
                 secret_key=os.environ['MINIO_ROOT_PASSWORD'],
                 secure=os.getenv('MINIO_SECURE', 'false').lower() == 'true')


def sha256_of(path):
    digest = hashlib.sha256()
    with open(path, 'rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def upload(paths, minio=None):
    minio = minio or client()
    for raw in paths:
        path = Path(raw)
        digest, size = sha256_of(path), path.stat().st_size
        minio.fput_object(BUCKET, PREFIX + path.name, str(path), metadata={'sha256': digest})
        stat = minio.stat_object(BUCKET, PREFIX + path.name)
        if stat.size != size:
            raise RuntimeError('BACKUP_SIZE_MISMATCH')
        print(f'UPLOADED {PREFIX + path.name} bytes={size} sha256={digest}')


def list_backups(minio=None):
    minio = minio or client()
    items = [o for o in minio.list_objects(BUCKET, prefix=PREFIX) if o.object_name.endswith('.dump')]
    return sorted(items, key=lambda o: o.object_name)


def fetch_latest(folder, minio=None):
    minio = minio or client()
    items = list_backups(minio)
    if not items:
        raise RuntimeError('NO_BACKUP_FOUND')
    latest = items[-1].object_name
    Path(folder).mkdir(parents=True, exist_ok=True)
    for name in (latest, latest[:-len('.dump')] + '.counts.txt'):
        target = Path(folder) / Path(name).name
        minio.fget_object(BUCKET, name, str(target))
        expected = minio.stat_object(BUCKET, name).metadata.get('x-amz-meta-sha256')
        if expected and sha256_of(target) != expected:
            raise RuntimeError('BACKUP_CHECKSUM_MISMATCH')
    print('FETCHED', Path(latest).name, 'checksum OK')


if __name__ == '__main__':
    command = sys.argv[1] if len(sys.argv) > 1 else ''
    try:
        if command == 'upload' and len(sys.argv) >= 3:
            upload(sys.argv[2:])
        elif command == 'fetch-latest' and len(sys.argv) == 3:
            fetch_latest(sys.argv[2])
        elif command == 'list':
            for o in list_backups():
                print(o.object_name, o.size, o.last_modified)
        else:
            print(__doc__)
            sys.exit(2)
    except Exception as exc:                       # hanya nama/kode error, tanpa URL atau kredensial
        print('BACKUP_ERROR', type(exc).__name__, str(exc) if str(exc).isupper() else '')
        sys.exit(1)
