"""Current configured source hashes -> validation -> atomic clean snapshot."""
import argparse
import hashlib
import json
import logging
import os
from pathlib import Path
import sys

from ingest_raw import SPECS, config_sources, read_csv_bytes
from transform_rules import RULE_VERSION, TABLES, transform

LOG=logging.getLogger('olilacakes.transform')

def configured_inputs(config):
    snapshot={};rows={}
    for item,path in config_sources(config):
        blob=path.read_bytes();records=read_csv_bytes(blob,SPECS[item['source']][1])
        snapshot[item['source']]={'sha256':hashlib.sha256(blob).hexdigest(),'filename':path.name,'expected_rows':len(records)}
        mapping=SPECS[item['source']][1]
        rows[item['source']]=[dict({dst:payload[src] for dst,src in mapping.items()},ingestion_file_id=None,nomor_baris_file=line,source_payload=payload) for line,payload in records]
    return snapshot,rows

def write_report(path,report):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(path)

def engine_for_dwh():
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL
    return create_engine(URL.create('postgresql+psycopg2',username=os.environ['DWH_USER'],password=os.environ['DWH_PASSWORD'],host=os.getenv('DWH_HOST','dwh-db'),port=int(os.getenv('DWH_PORT','5432')),database=os.environ['DWH_DB']),pool_pre_ping=True,connect_args={'connect_timeout':10},isolation_level='REPEATABLE READ')

def select_raw(conn,snapshot):
    from sqlalchemy import text
    raw={}
    for source,pinned in snapshot.items():
        manifest=conn.execute(text("SELECT file_id,jumlah_baris,sha256,raw_object FROM staging.ingestion_file WHERE sumber=:source AND sha256=:sha AND status='SUKSES'"),{'source':source,'sha':pinned['sha256']}).mappings().one_or_none()
        if manifest is None:raise ValueError('ACTIVE_SOURCE_NOT_INGESTED:'+source)
        file_id=manifest['file_id'];pinned['file_id']=file_id;pinned['raw_object']=manifest['raw_object']
        table=SPECS[source][0]  # Constant allow-list, never an arbitrary SQL identifier.
        raw[source]=[dict(row) for row in conn.execute(text(f'SELECT * FROM staging.{table} WHERE ingestion_file_id=:id ORDER BY nomor_baris_file'),{'id':file_id}).mappings()]
        if len(raw[source])!=pinned['expected_rows'] or len(raw[source])!=manifest['jumlah_baris']:raise ValueError('RAW_ROW_COUNT_MISMATCH:'+source)
        if any(str(row['source_sha256']).strip()!=pinned['sha256'] for row in raw[source]):raise ValueError('RAW_SHA_LINEAGE_MISMATCH:'+source)
    return raw

def check_raw_payloads(raw,configured):
    for source,rows in raw.items():
        expected=configured[source]
        if len(rows)!=len(expected):raise ValueError('RAW_COUNT_CHANGED:'+source)
        for actual,wanted in zip(rows,expected):
            if actual['nomor_baris_file']!=wanted['nomor_baris_file'] or actual['source_payload']!=wanted['source_payload']:raise ValueError('RAW_PAYLOAD_MISMATCH:'+source)
            if any(actual[key]!=wanted[key] for key in SPECS[source][1]):raise ValueError('RAW_COLUMN_MISMATCH:'+source)

def save_issues(conn,batch,issues,snapshot):
    from sqlalchemy import text
    if not issues:return
    conn.execute(text('''INSERT INTO staging.transform_issue
      (batch_id,sumber,ingestion_file_id,nomor_baris_file,severity,kode_aturan,alasan)
      VALUES (:batch_id,:sumber,:ingestion_file_id,:nomor_baris_file,:severity,:kode_aturan,:alasan)'''),[dict(i,batch_id=batch) for i in issues])
    rejects=[dict(i,batch_id=batch,nama_file=snapshot[i['sumber']]['filename']) for i in issues if i['severity']=='ERROR']
    if rejects:conn.execute(text('''INSERT INTO staging.staging_reject_log
      (batch_id,sumber,nama_file,nomor_baris_file,kode_aturan,alasan)
      VALUES (:batch_id,:sumber,:nama_file,:nomor_baris_file,:kode_aturan,:alasan)'''),rejects)

def publish_clean(conn,batch,clean,snapshot):
    from sqlalchemy import text
    for source,rows in clean.items():
        table=TABLES[source];conn.execute(text(f'DELETE FROM staging.{table}'))
        if not rows:continue
        columns=list(rows[0])+['batch_id']
        values=[f'CAST(:{c} AS jsonb)' if c in ['source_payload','atribut_jenjang'] else ':'+c for c in columns]
        statement=text(f"INSERT INTO staging.{table} ({','.join(columns)}) VALUES ({','.join(values)})")
        for start in range(0,len(rows),1000):
            chunk=[]
            for row in rows[start:start+1000]:
                out=dict(row,batch_id=batch)
                for key in ['source_payload','atribut_jenjang']:
                    if key in out:out[key]=json.dumps(out[key],ensure_ascii=False)
                chunk.append(out)
            conn.execute(statement,chunk)
        if conn.execute(text(f'SELECT count(*) FROM staging.{table}')).scalar_one()!=len(rows):raise ValueError('CLEAN_ROW_COUNT_MISMATCH:'+source)
    conn.execute(text('''INSERT INTO staging.clean_snapshot(singleton,batch_id,input_snapshot) VALUES (true,:batch,CAST(:snapshot AS jsonb))
      ON CONFLICT(singleton) DO UPDATE SET batch_id=excluded.batch_id,input_snapshot=excluded.input_snapshot,waktu_terbit=now()'''),{'batch':batch,'snapshot':json.dumps(snapshot)})

def safe_error(exc):
    if type(exc) is ValueError:
        value=str(exc)
        prefixes=['ACTIVE_SOURCE_NOT_INGESTED:','RAW_ROW_COUNT_MISMATCH:','RAW_SHA_LINEAGE_MISMATCH:',
                  'RAW_COUNT_CHANGED:','RAW_PAYLOAD_MISMATCH:','RAW_COLUMN_MISMATCH:','CLEAN_ROW_COUNT_MISMATCH:']
        if value=='TRANSFORM_ALREADY_RUNNING' or any(value==prefix+source for prefix in prefixes for source in TABLES):return value
    return type(exc).__name__

def database_transform(config,report_path):
    from sqlalchemy import text
    snapshot,configured=configured_inputs(config);engine=engine_for_dwh();batch=None
    try:
        with engine.begin() as conn:
            batch=conn.execute(text("INSERT INTO dw.log_etl(nama_proses,status) VALUES ('transform_clean_v1','BERJALAN') RETURNING batch_id")).scalar_one()
            conn.execute(text("INSERT INTO staging.transform_run(batch_id,rule_version,input_snapshot,status) VALUES (:batch,:version,CAST(:snapshot AS jsonb),'BERJALAN')"),{'batch':batch,'version':RULE_VERSION,'snapshot':json.dumps(snapshot)})
        with engine.begin() as conn:
            if not conn.execute(text('SELECT pg_try_advisory_xact_lock(1753202601)')).scalar_one():raise ValueError('TRANSFORM_ALREADY_RUNNING')
            raw=select_raw(conn,snapshot);check_raw_payloads(raw,configured)
            configured=None   # salinan CSV tidak dipakai lagi; lepaskan memori sebelum transform
            clean,issues,summary=transform(raw)
            raw=None          # baris mentah tidak dipakai lagi setelah transform
            report=dict(summary,batch_id=batch,input_snapshot=snapshot,mode='database',published=not bool(summary['errors']))
            save_issues(conn,batch,issues,snapshot)
            if not summary['errors']:publish_clean(conn,batch,clean,snapshot)
            status='GAGAL' if summary['errors'] else 'SUKSES'
            conn.execute(text('''UPDATE staging.transform_run SET status=:status,summary=CAST(:summary AS jsonb),
              input_snapshot=CAST(:snapshot AS jsonb),waktu_selesai=clock_timestamp() WHERE batch_id=:batch'''),{'status':status,'summary':json.dumps(report),'snapshot':json.dumps(snapshot),'batch':batch})
            conn.execute(text('''UPDATE dw.log_etl SET status=:status,waktu_selesai=clock_timestamp(),baris_dibaca=:read,
              baris_dimuat=:loaded,baris_ditandai=:issues,pesan_error=:error WHERE batch_id=:batch'''),{'status':status,'read':sum(summary['rows_raw'].values()),'loaded':sum(summary['rows_clean'].values()) if status=='SUKSES' else 0,'issues':len(issues),'error':'Quality gate gagal; clean sebelumnya dipertahankan' if status=='GAGAL' else None,'batch':batch})
    except Exception as exc:
        code=safe_error(exc)
        recovered=None
        if batch is not None:
            with engine.begin() as conn:
                state=conn.execute(text('SELECT status,summary FROM staging.transform_run WHERE batch_id=:batch'),{'batch':batch}).mappings().one_or_none()
                # A connection can drop after COMMIT succeeds. Do not relabel a
                # committed snapshot GAGAL merely because its acknowledgement was lost.
                if state and state['status'] in ('SUKSES','GAGAL') and state['summary'] and 'errors' in state['summary']:
                    recovered=state['summary']
                else:
                    conn.execute(text("UPDATE dw.log_etl SET status='GAGAL',waktu_selesai=clock_timestamp(),baris_dimuat=0,pesan_error=:err WHERE batch_id=:batch AND status='BERJALAN'"),{'err':code,'batch':batch})
                    conn.execute(text("UPDATE staging.transform_run SET status='GAGAL',waktu_selesai=clock_timestamp(),summary=CAST(:summary AS jsonb) WHERE batch_id=:batch AND status='BERJALAN'"),{'summary':json.dumps({'error_code':code}),'batch':batch})
        if recovered is None:
            LOG.error('Transform failed error_code=%s; clean transaction rolled back',code)
            return 3
        report=recovered;summary=recovered
        LOG.warning('Hasil transaksi dipulihkan dari audit batch_id=%s',batch)
    finally:engine.dispose()
    # Report IO happens AFTER the DB commit. Failure must not mislabel a published snapshot.
    try:write_report(report_path,report)
    except OSError:LOG.warning('Laporan lokal tidak tersimpan; hasil lengkap tersedia di staging.transform_run.summary')
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if summary['errors']:return 2
    print('TRANSFORM_CLEAN_OK - snapshot clean terbit; fact DWH belum dimuat.')
    return 0

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--config',default='/opt/airflow/data/ingestion_sources.json')
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--report',default='/opt/airflow/logs/transform/latest_report.json')
    args=parser.parse_args()
    if args.offline:
        snapshot,raw=configured_inputs(args.config);clean,issues,summary=transform(raw)
        report=dict(summary,input_snapshot=snapshot,mode='offline',published=False)
        write_report(args.report,report);print(json.dumps(report,ensure_ascii=False,indent=2))
        if issues:print(json.dumps(issues[:10],ensure_ascii=False))
        print('OFFLINE_QUALITY_OK' if not summary['errors'] else 'OFFLINE_QUALITY_FAILED')
        return 2 if summary['errors'] else 0
    return database_transform(args.config,args.report)

if __name__=='__main__':
    logging.basicConfig(level=logging.INFO,format='%(levelname)s %(message)s')
    try:sys.exit(main())
    except Exception as exc:
        LOG.error('Transform stopped error_type=%s',type(exc).__name__)
        sys.exit(3)
