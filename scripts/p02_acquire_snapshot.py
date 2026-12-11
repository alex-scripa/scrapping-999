"""Bounded schema probe and local backup. No restore, app startup or migrations."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import threading
from datetime import datetime, timezone
import uuid

ROOT = Path(__file__).resolve().parents[1]
CONTAINER = 'cb5e08bf74615e5069315a9d8d6116cb50d638014c2757805a2437a155d8e5d7'
IMAGE = 'sha256:b0f9560a2de083e2cc7382e75f808c7381a32852a7ec49117deedb300e552b24'
SQL = """BEGIN READ ONLY;
SET LOCAL statement_timeout = '5s';
SET LOCAL lock_timeout = '1s';
SELECT json_build_object('database_name',current_database(),
 'server_version',current_setting('server_version'),
 'database_bytes',pg_database_size(current_database()));
SELECT json_build_object('table_schema',table_schema,'table_name',table_name,
 'column_name',column_name,'data_type',data_type)
FROM information_schema.columns WHERE table_schema='public' AND table_name IN
 ('property_listing','property_listing_version','property_listing_review_event',
  'experimental_dataset','experimental_dataset_row','flyway_schema_history')
ORDER BY table_name,ordinal_position;
COMMIT;
"""
CLEAR_PG = 'unset PGSERVICE PGSERVICEFILE PGHOST PGHOSTADDR PGPORT PGDATABASE PGUSER PGOPTIONS; '
PSQL = CLEAR_PG + 'exec timeout -s KILL 25 psql -h /var/run/postgresql -p 5432 -X -q -t -A -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d scrapping999'
DUMP = CLEAR_PG + "export PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=600000'; " + 'exec timeout -s KILL 890 pg_dump -h /var/run/postgresql -p 5432 -U "$POSTGRES_USER" -d scrapping999 --format=custom --lock-wait-timeout=5s'


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def call(args, **kw):
    return subprocess.run(args, check=True, timeout=30, capture_output=True, **kw)


def main():
    # Require an exact grant for this implementation before any Docker call.
    grant = json.loads((ROOT / 'docs/evidence/p02/acquisition-grant.json').read_text('utf-8'))
    if (grant.get('script_sha256') != digest(Path(__file__))
            or grant.get('container_id') != CONTAINER or grant.get('image_id') != IMAGE
            or grant.get('action') != 'schema-probe-and-backup-once'
            or grant.get('status') != 'AUTHORIZED'):
        raise RuntimeError('Missing or mismatched exact grant')
    review = ROOT / grant['review_path']
    if digest(review) != grant['review_sha256']:
        raise RuntimeError('Review hash mismatch')
    # Exclusive marker consumes this one-use grant. Never delete/reset it automatically.
    evidence = ROOT / 'docs/evidence/p02'
    with (evidence / 'acquisition-grant.used').open('x', encoding='utf-8') as stream:
        stream.write(datetime.now(timezone.utc).isoformat())
    template = '{"id":{{json .Id}},"image":{{json .Image}},"running":{{json .State.Running}},"labels":{{json .Config.Labels}}}'
    info = json.loads(call(['docker', 'inspect', '--format', template, CONTAINER]).stdout)
    labels = info['labels']
    if (info['id'] != CONTAINER or info['image'] != IMAGE or not info['running']
            or labels.get('com.docker.compose.project') != 'scrapping-999'
            or labels.get('com.docker.compose.service') != 'postgres'
            or labels.get('com.docker.compose.project.working_dir', '').replace('\\', '/').lower()
               != ROOT.as_posix().lower()):
        raise RuntimeError('Source identity mismatch')
    # Inspect is restricted to identity/labels; environment credentials are never read.
    del info
    call(['docker', 'exec', CONTAINER, 'timeout', '-s', 'KILL', '2', 'true'])
    probe = call(['docker', 'exec', '-i', CONTAINER, 'sh', '-c', PSQL], input=SQL.encode())
    lines = probe.stdout.decode('utf-8').splitlines()
    records = [json.loads(line) for line in lines if line.strip()]
    db = records[0]
    if db['database_name'] != 'scrapping999' or not str(db['server_version']).startswith('17.'):
        raise RuntimeError('Unexpected database or server version')
    (evidence / 'source-schema-probe.json').write_text(json.dumps({
        'utc': datetime.now(timezone.utc).isoformat(), 'container_id': CONTAINER,
        'image_id': IMAGE, 'exit_code': 0, 'records': records}, indent=2), 'utf-8')
    size = int(db['database_bytes'])
    destination = ROOT / 'runtime/backups'
    destination.mkdir(parents=True, exist_ok=True)
    required = 3 * size + 2 * 1024**3
    if size <= 0 or size > 8 * 1024**3 or shutil.disk_usage(destination).free < required:
        raise RuntimeError('Database size/disk budget exceeds reviewed envelope')
    token = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid.uuid4().hex[:8]
    path = destination / ('scrapping999-p02-' + token + '.dump')
    meta = {'status': 'STARTED', 'started_at': datetime.now(timezone.utc).isoformat(),
            'container_id': CONTAINER, 'image_id': IMAGE, 'database': db,
            'script_sha256': digest(Path(__file__)), 'file': str(path),
            'format': 'pg_dump custom', 'sanitized': False, 'restored': False,
            'wall_limit_seconds': 900, 'output_byte_limit': 2 * size + 1024**3,
            'required_free_bytes': required,
            'stderr_policy': 'DEVNULL: no raw error payload or unbounded stderr disk sidecars'}
    try:
        with path.open('xb') as output:
            args = ['docker', 'exec', CONTAINER, 'sh', '-c', DUMP]
            process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            timer = threading.Timer(900, lambda: process.kill() if process.poll() is None else None)
            timer.start()
            try:
                written = 0
                for chunk in iter(lambda: process.stdout.read(1024 * 1024), b''):
                    if written + len(chunk) > meta['output_byte_limit']:
                        raise RuntimeError('Backup byte limit exceeded')
                    output.write(chunk)
                    written += len(chunk)
                process.wait(timeout=10)
                meta['pg_dump_exit'] = process.returncode
                if process.returncode != 0:
                    raise RuntimeError('pg_dump failed; raw stderr intentionally discarded')
            finally:
                timer.cancel()
                process.stdout.close()
                if process.poll() is None:
                    process.kill()
                    process.wait(timeout=10)
        meta['pg_dump_exit'] = process.returncode
        meta['bytes'] = path.stat().st_size
        if not 0 < meta['bytes'] <= meta['output_byte_limit']:
            raise RuntimeError('Final archive size outside budget')
        meta['sha256'] = digest(path)
        # These commands read the archive only, without a target DB connection.
        with path.open('rb') as stream:
            toc = call(['docker', 'exec', '-i', CONTAINER, 'timeout', '-s', 'KILL', '25', 'pg_restore', '--list'], stdin=stream)
        path.with_suffix('.dump.toc.txt').write_bytes(toc.stdout)
        with path.open('rb') as stream:
            result = subprocess.run(['docker', 'exec', '-i', CONTAINER,
                                     'timeout', '-s', 'KILL', '290', 'pg_restore', '--file=/dev/null'],
                                    stdin=stream, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=300)
        meta['archive_full_read_exit'] = result.returncode
        if result.returncode:
            raise RuntimeError('Archive full-read validation failed')
        meta['archive_full_read_exit'] = result.returncode
        meta['toc_exit'] = 0
        meta['status'] = 'BACKUP_CREATED_NOT_SANITIZED_NOT_PROFILE_APPROVED'
        path.with_suffix('.dump.sha256').write_text(meta['sha256'] + '  ' + path.name + '\n', 'utf-8')
    except Exception as exc:
        meta['status'] = 'FAILED_DO_NOT_USE'
        meta['error_type'] = type(exc).__name__
        raise
    finally:
        meta['completed_at'] = datetime.now(timezone.utc).isoformat()
        path.with_suffix('.dump.metadata.json').write_text(json.dumps(meta, indent=2), 'utf-8')
        (evidence / 'acquisition-result.json').write_text(json.dumps(meta, indent=2), 'utf-8')
    print(json.dumps(meta, indent=2))


if __name__ == '__main__':
    main()
