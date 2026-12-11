#!/usr/bin/env python3
"""Bounded local fixture lifecycle. Default is offline; execution needs exact reviewed grant."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import secrets
import stat
import shutil
import subprocess
import sys
import tarfile
import time
import xml.etree.ElementTree as ET

from smoke_preflight import ROOT, SPEC, TESTS, check, sha, supplement_inputs

if not __debug__:
    raise SystemExit('Unsafe Python optimization: fixture safety assertions must be enabled')

LABEL = 'scrapping999.fixture-smoke'
SAFE_PATH = '/opt/java/openjdk/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin'


class DockerOperationError(RuntimeError):
    def __init__(self, operation, output):
        super().__init__('Docker operation failed: ' + operation + '; see sanitized events')
        self.output = output


def missing_prerequisite(error):
    return isinstance(error, FileNotFoundError) or (isinstance(error, DockerOperationError) and
            (('has not been downloaded' in error.output and 'offline mode' in error.output)
             or 'executable file not found' in error.output))


def host_environment():
    # No .env, inherited datasource, Docker context, Java/Maven flags, proxies or config imports.
    return {k: v for k, v in os.environ.items() if k.upper() in {'SYSTEMROOT', 'WINDIR', 'PATH', 'TEMP', 'TMP'}}


def repository_snapshot():
    paths = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'],
                                    cwd=ROOT, env=host_environment()).decode('utf-8').split('\0')
    files = {}
    for name in sorted(set(paths)):
        path = ROOT / name
        if not name or not path.is_file():
            continue
        if '.env' in Path(name).parts or not path.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError('Private/external input cannot be snapshotted: ' + name)
        files[name] = sha(path)
    digest = hashlib.sha256(''.join(p + '\0' + h + '\n' for p, h in files.items()).encode()).hexdigest()
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, env=host_environment()).decode().strip()
    branch = subprocess.check_output(['git', 'branch', '--show-current'], cwd=ROOT, env=host_environment()).decode().strip()
    return {'head': head, 'branch': branch, 'manifest_sha256': digest, 'files': files}


def validate_inspect(data, image, token, network, database=False):
    host, config = data['HostConfig'], data['Config']
    assert data['Image'] == image, 'image changed'
    assert config.get('Labels', {}).get(LABEL) == token, 'ownership label differs'
    assert host['NetworkMode'] == network, 'network differs'
    assert not host.get('Privileged') and not host.get('PublishAllPorts'), 'privilege/publish'
    assert not host.get('PortBindings') and not data.get('NetworkSettings', {}).get('Ports'), 'published/exposed ports'
    assert not host.get('Binds') and not host.get('Devices') and not host.get('ExtraHosts'), 'host access'
    assert not host.get('VolumesFrom') and not host.get('Links'), 'foreign namespace'
    assert not host.get('PidMode') and host.get('IpcMode', '') in ('', 'private'), 'host process namespace'
    assert 'ALL' in [v.upper() for v in host.get('CapDrop') or []] and not host.get('CapAdd'), 'capabilities'
    assert any(v.startswith('no-new-privileges') for v in host.get('SecurityOpt') or []), 'privilege escalation'
    assert 0 < host.get('Memory', 0) <= 2 * 1024**3 and 0 < host.get('PidsLimit', 0) <= 256, 'resource limits'
    mounts = data.get('Mounts', [])
    allowed = {'/var/lib/postgresql/data', '/var/run/postgresql'} if database else set()
    assert all(m['Type'] == 'tmpfs' and m['Destination'] in allowed for m in mounts), 'foreign/persistent mount'
    if database:
        assert config['User'] == '70:70', 'unverified PostgreSQL UID'
        assert set(host.get('Tmpfs', {})) == allowed, 'PGDATA must be tmpfs'


def junit_totals(directory, expected):
    files = sorted(directory.glob('TEST-*.xml'))
    assert len(files) == len(expected), 'missing/extra JUnit suites'
    names, total = set(), 0
    for path in files:
        suite = ET.parse(path).getroot()
        names.add(suite.attrib['name'])
        assert int(suite.attrib.get('tests', 0)) > 0, 'empty test suite'
        for key in ('failures', 'errors', 'skipped'):
            assert int(suite.attrib.get(key, 0)) == 0, key + ' in ' + suite.attrib['name']
        total += int(suite.attrib['tests'])
    assert names == set(expected), 'wrong selected suite'
    if expected == TESTS:
        assert total == len(TESTS), 'expected exactly one smoke test method per selected suite'
    return {'tests': total, 'failures': 0, 'errors': 0, 'skipped': 0}


def tls_script():
    # Generated ONLY inside approved, network-none runner. No private keys enter the repository.
    base = 'keytool -storetype PKCS12 -storepass fixture-only -keypass fixture-only -noprompt '
    lines = ['set -eu', 'mkdir -p /smoke/tls', 'cd /smoke/tls', 'umask 077']
    lines += [base + '-keystore ca.p12 -genkeypair -alias ca -keyalg RSA -keysize 2048 -validity 2 -dname CN=fixture-ca -ext bc:c=ca:true',
              base + '-keystore ca.p12 -exportcert -alias ca -rfc -file ca.pem',
              base + '-keystore truststore.p12 -importcert -alias fixture-ca -file ca.pem']
    for stem, ip in [('server', '127.0.0.1'), ('wrong-san-server', '127.0.0.2')]:
        lines += [base + f'-keystore {stem}.p12 -genkeypair -alias server -keyalg RSA -keysize 2048 -validity 2 -dname CN=fixture-server',
                  base + f'-keystore {stem}.p12 -certreq -alias server -file {stem}.csr',
                  base + f'-keystore ca.p12 -gencert -alias ca -infile {stem}.csr -outfile {stem}.pem -rfc -validity 2 -ext SAN=IP:{ip} -ext EKU=serverAuth -ext KU=digitalSignature,keyEncipherment',
                  base + f'-keystore {stem}.p12 -importcert -alias fixture-ca -file ca.pem',
                  base + f'-keystore {stem}.p12 -importcert -alias server -file {stem}.pem']
    lines += [base + '-keystore untrusted-server.p12 -genkeypair -alias server -keyalg RSA -keysize 2048 -validity 2 -dname CN=untrusted-fixture -ext SAN=IP:127.0.0.1 -ext EKU=serverAuth',
              base + '-keystore server.p12 -exportcert -alias server -rfc -file server.pem',
              'sha256sum ca.pem server.pem server.p12 truststore.p12 wrong-san-server.p12 untrusted-server.p12 > hashes.txt']
    return '\n'.join(lines) + '\n'


class Lifecycle:
    def __init__(self, spec, out):
        self.spec, self.out = spec, out
        self.token, self.password = secrets.token_hex(12), secrets.token_hex(24)
        self.ids, self.events = {}, []
        self.deadline = time.monotonic() + spec['limits']['overall_seconds']
        self.docker = shutil.which('docker')
        if not self.docker:
            raise FileNotFoundError('Docker CLI unavailable')
        self.config_dir = out / 'docker-config'
        self.config_dir.mkdir()

    def command(self, args, *, data=None, timeout=30, teardown=False, allow_failure=False):
        budget = min(timeout, (self.teardown_deadline if teardown else self.deadline) - time.monotonic())
        if budget <= 0:
            raise TimeoutError('overall fixture deadline')
        command = [self.docker, '--config', str(self.config_dir), '--host', self.spec['docker_endpoint'], *args]
        result = subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                timeout=budget, env=host_environment(), check=False)
        output = result.stdout.decode('utf-8', errors='replace').replace(self.password, '<fixture-secret>')
        self.events.append({'args': [a.replace(self.password, '<fixture-secret>') for a in args],
                            'exit': result.returncode, 'output': output})
        if result.returncode and not allow_failure:
            raise DockerOperationError(args[0], output)
        return output.strip()

    def inspect(self, container, *, teardown=False):
        return json.loads(self.command(['inspect', container], teardown=teardown))[0]

    def register(self, kind, args):
        name = 'fixture-' + self.token + '-' + kind
        registry = self.out / 'owned-resources.json'
        registry.write_text(json.dumps({'token': self.token, 'ids': self.ids, 'intended_create_name': name}, indent=2))
        try:
            cid = self.command(['create', '--name', name, '--pull', 'never', '--label', LABEL + '=' + self.token,
                            '--no-healthcheck',
                            '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true',
                            '--memory', '2g' if kind == 'runner' else '512m', '--cpus', '1',
                            '--pids-limit', '256', *args])
        except Exception:
            # A timed-out create may have succeeded. Recover only this exact name AND owned label.
            self.teardown_deadline = time.monotonic() + 10
            try:
                created = self.inspect(name, teardown=True)
                if created['Config']['Labels'].get(LABEL) == self.token:
                    self.ids[kind] = created['Id']
                    registry.write_text(json.dumps({'token': self.token, 'ids': self.ids}, indent=2))
            except Exception:
                pass
            raise
        assert len(cid) == 64 and all(c in '0123456789abcdef' for c in cid), 'invalid container ID'
        self.ids[kind] = cid
        (self.out / 'owned-resources.json').write_text(json.dumps({'token': self.token, 'ids': self.ids}, indent=2))
        return cid

    def execute(self, runner, args, *, data=None, timeout=30):
        return self.command(['exec', '-i', runner, 'env', '-i', 'PATH=' + SAFE_PATH,
                             'HOME=/root', 'JAVA_HOME=/opt/java/openjdk', *args], data=data, timeout=timeout)

    def execute_with_reports(self, runner, args, directory, timeout):
        original = None
        try:
            self.execute(runner, args, timeout=timeout)
        except BaseException as error:
            original = error
        finally:
            created = False
            capture_error = None
            try:
                owned = self.inspect(runner)
                assert owned['Id'] == runner and owned['Config']['Labels'].get(LABEL) == self.token, 'artifact ownership differs'
                assert directory.parent == self.out, 'report directory must be direct owned run child'
                directory.mkdir()
                created = True
                self.command(['cp', runner + ':/smoke/work/backend/target/surefire-reports/.', str(directory)])
            except Exception as error:
                capture_error = error
            finally:
                # A failed cp may already have written raw partial reports. Always process them.
                if created:
                    try:
                        self.sanitize_captured_reports(directory)
                    except Exception as error:
                        self.events.append({'artifact_redaction_error': str(error).replace(self.password, '<fixture-secret>')})
                        if capture_error is None:
                            capture_error = error
            if capture_error is not None:
                self.events.append({'artifact_capture_error': str(capture_error).replace(self.password, '<fixture-secret>')})
                if original is None:
                    raise capture_error
        if original is not None:
            raise original

    def sanitize_captured_reports(self, directory):
        """Only this newly-created owned tree; no symlink/reparse traversal or shared deletion."""
        failures = []
        def visit(path):
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 0x400:
                if stat.S_ISDIR(info.st_mode) and not path.is_symlink():
                    path.rmdir()  # Windows junction itself, never its target.
                else:
                    path.unlink()
                return
            if stat.S_ISDIR(info.st_mode):
                for child in path.iterdir():
                    try:
                        visit(child)
                    except Exception as error:
                        failures.append(str(error))
                return
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                path.unlink()  # Remove only the captured entry, never write through a special/hard link.
                return
            try:
                data = path.read_bytes().replace(self.password.encode(), b'REDACTED_FIXTURE_SECRET')
                path.write_bytes(data)
                if self.password.encode() in path.read_bytes():
                    raise ValueError('Report redaction verification failed')
            except Exception as error:
                path.unlink()  # Exact owned artifact, fail closed on read/write/redaction failure.
                failures.append(str(error))
        visit(directory)
        if failures:
            raise RuntimeError('Captured report removed after redaction failure: ' + '; '.join(failures))

    def teardown(self):
        self.teardown_deadline = time.monotonic() + 30
        failures = []
        for kind in ('postgres', 'runner'):
            if kind not in self.ids:
                continue
            cid = self.ids[kind]
            try:
                item = self.inspect(cid, teardown=True)
                assert item['Id'] == cid and item['Config']['Labels'].get(LABEL) == self.token
                self.command(['rm', '-f', cid], teardown=True, timeout=10)
            except Exception as error:
                failures.append({'id': cid, 'error': str(error)})
        return failures

    def run(self):
        images = self.spec['images']
        assert self.command(['info', '--format', '{{.OSType}}']) == 'linux'
        for meta in images.values():
            image = json.loads(self.command(['image', 'inspect', meta['id']]))[0]
            assert image['Id'] == meta['id'] and image['Os'] == 'linux' and image['Architecture'] == 'amd64'
        runner = self.register('runner', ['--network', 'none', '--entrypoint', '/bin/sh',
                    images['runner']['id'], '-c', 'exec env -i PATH=' + SAFE_PATH + ' sleep 360'])
        validate_inspect(self.inspect(runner), images['runner']['id'], self.token, 'none')
        self.command(['start', runner])
        self.execute(runner, ['sh', '-c', 'test "$(ls /sys/class/net)" = lo; ! grep -qE "^[^[:space:]]+[[:space:]]+00000000[[:space:]]" /proc/net/route'])
        self.execute(runner, ['sh', '-c', 'test ! -e /smoke; mkdir -p /smoke/work'])
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode='w') as tar:
            for path in self.spec['files']:
                tar.add(ROOT / path, arcname=path, recursive=False)
        self.command(['cp', '-', runner + ':/smoke/work'], data=archive.getvalue())
        # Verify bytes after copy, before any compiler/application. No image's old source is used.
        sums = ''.join(h + '  ' + p + '\n' for p, h in self.spec['files'].items()).encode()
        self.execute(runner, ['sh', '-c', 'cd /smoke/work; sha256sum -c -'], data=sums)
        for kind, prefix in [('dists', '/root/.m2/wrapper/'), ('repository', '/root/.m2/')]:
            hashes = json.loads((ROOT / self.spec['images']['runner'][kind + '_manifest']).read_text(encoding='utf-8'))
            checks = ''.join(h + '  ' + prefix + p + '\n' for p, h in hashes.items()).encode()
            self.execute(runner, ['sha256sum', '-c', '-'], data=checks)
        supplement = supplement_inputs(self.spec)
        if supplement:
            archive = io.BytesIO()
            with tarfile.open(fileobj=archive, mode='w') as tar:
                for source, relative, digest in supplement:
                    # Snapshot verified bytes into regular tar entries; never follow links during tar.add.
                    payload = source.read_bytes()
                    assert hashlib.sha256(payload).hexdigest() == digest, 'supplement changed after preflight'
                    info = tarfile.TarInfo(relative)
                    info.size, info.mode = len(payload), 0o644
                    tar.addfile(info, io.BytesIO(payload))
            self.command(['cp', '-', runner + ':/root/.m2/repository'], data=archive.getvalue())
            checks = ''.join(digest + '  /root/.m2/repository/' + relative + '\n' for _, relative, digest in supplement).encode()
            self.execute(runner, ['sha256sum', '-c', '-'], data=checks)
        maven = images['runner']['maven_executable']
        assert maven.startswith('/') and ' ' not in maven and '..' not in maven
        self.execute(runner, ['java', '-version'])
        self.execute(runner, [maven, '-version'])
        agent = '-javaagent:/root/.m2/repository/org/mockito/mockito-core/5.23.0/mockito-core-5.23.0.jar'
        safety_dir = self.out / 'pure-safety'
        self.execute_with_reports(runner, ['sh', '-c', 'cd /smoke/work/backend; exec "$1" -o -B -Dtest=SmokeSafetyConfigurationTest -DfailIfNoTests=true "$2" test', 'smoke', maven, '-DargLine=' + agent], safety_dir, 120)
        safety = junit_totals(safety_dir, ['com.project.scrapping999.smoke.SmokeSafetyConfigurationTest'])
        self.execute(runner, ['sh', '-c', 'rm -f /smoke/work/backend/target/surefire-reports/TEST-*.xml'])
        self.execute(runner, ['sh', '-s'], data=tls_script().encode(), timeout=60)
        tls_dir = self.out / 'tls-public'
        tls_dir.mkdir()
        for name in ('ca.pem', 'server.pem', 'hashes.txt'):
            self.command(['cp', runner + ':/smoke/tls/' + name, str(tls_dir / name)])
        dbuser = 'smoke_' + self.token
        pg = self.register('postgres', ['--network', 'container:' + runner, '--user', '70:70',
                '--tmpfs', '/var/lib/postgresql/data:rw,noexec,nosuid,size=268435456,mode=0700,uid=70,gid=70',
                '--tmpfs', '/var/run/postgresql:rw,noexec,nosuid,size=16777216,mode=03775,uid=70,gid=70',
                '-e', 'POSTGRES_USER=' + dbuser, '-e', 'POSTGRES_PASSWORD=' + self.password,
                '-e', 'POSTGRES_DB=postgres', '-e', 'PGDATA=/var/lib/postgresql/data/pgdata',
                '--entrypoint', '/usr/local/bin/docker-entrypoint.sh', images['postgres']['id'],
                'postgres', '-c', 'listen_addresses=127.0.0.1', '-c', 'max_connections=10',
                '-c', 'shared_buffers=32MB'])
        validate_inspect(self.inspect(pg), images['postgres']['id'], self.token, 'container:' + runner, True)
        self.command(['start', pg])
        ready_until = min(self.deadline, time.monotonic() + 120)
        while True:
            output = self.command(['exec', pg, 'pg_isready', '-h', '127.0.0.1', '-U', dbuser], allow_failure=True)
            if 'accepting connections' in output:
                break
            if time.monotonic() >= ready_until:
                raise TimeoutError('PostgreSQL readiness deadline')
            time.sleep(0.25)
        for case in ('ingest', 'cleanup', 'tables'):
            db = 'fixture_' + self.token + '_' + case
            sql = f'CREATE DATABASE {db};\n\\connect {db}\nCREATE SCHEMA smoke_guard;\nCREATE TABLE smoke_guard.identity(token text NOT NULL, case_name text NOT NULL);\nINSERT INTO smoke_guard.identity VALUES (\'{self.token}\',\'{case}\');\n'
            self.command(['exec', '-i', pg, 'psql', '-v', 'ON_ERROR_STOP=1', '-U', dbuser, '-d', 'postgres'], data=sql.encode())
        # Inspect again immediately before Java. Exact owned namespace, no published ports or mounts.
        validate_inspect(self.inspect(runner), images['runner']['id'], self.token, 'none')
        validate_inspect(self.inspect(pg), images['postgres']['id'], self.token, 'container:' + runner, True)
        args = [maven, '-o', '-B', '-Dtest=FixtureIngestionSmokeTest,DiscoveryCleanupIsolationSmokeTest,FixtureTablePaginationSmokeTest',
                '-DfailIfNoTests=true', '-Dsurefire.failIfNoSpecifiedTests=true',
                '-Dfixture.smoke.enabled=true', '-Dfixture.smoke.token=' + self.token,
                '-Dfixture.smoke.password=' + self.password,
                '-DargLine=' + agent + ' -Djavax.net.ssl.trustStore=/smoke/tls/truststore.p12 -Djavax.net.ssl.trustStorePassword=fixture-only -Djavax.net.ssl.trustStoreType=PKCS12',
                'test']
        results = self.out / 'junit'
        self.execute_with_reports(runner, ['sh', '-c', 'cd /smoke/work/backend; exec "$@"', 'smoke', *args], results, 180)
        return {'pure_safety': safety, 'smoke': junit_totals(results, TESTS)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec', type=Path, default=SPEC)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--execute', action='store_true')
    parser.add_argument('--approval', type=Path)
    args = parser.parse_args(argv)
    if args.offline and args.execute:
        parser.error('--offline and --execute are mutually exclusive')
    try:
        spec = json.loads(args.spec.read_text(encoding='utf-8'))
        preflight = check(spec)
        if preflight['status'] != 'READY_FOR_SAFETY_REVIEW' or not args.execute:
            if not args.execute and preflight['status'] == 'READY_FOR_SAFETY_REVIEW':
                preflight['status'] = 'NOT_RUN'
                preflight['reason'] = 'No execution requested; exact fresh safety review and Coordinator grant required'
            print(json.dumps(preflight, indent=2))
            return 1 if preflight['errors'] else 2
        if not args.approval:
            raise ValueError('UNAVAILABLE: exact fresh safety review and Coordinator execution grant required')
        grant = json.loads(args.approval.read_text(encoding='utf-8'))
        if not (grant.get('verdict') == 'APPROVE' and grant.get('runtime_authorized') is True
                and grant.get('spec_sha256') == sha(args.spec) and grant.get('independent_reviewer')):
            raise ValueError('UNAVAILABLE: approval does not bind this exact contract')
    except (OSError, ValueError, TypeError) as error:
        print(str(error))
        return 2
    snapshot = repository_snapshot()
    started = time.monotonic()
    out = ROOT / 'docs/evidence' / ('smoke-' + time.strftime('%Y%m%dT%H%M%SZ', time.gmtime()) + '-' + secrets.token_hex(4))
    out.mkdir(parents=True)
    (out / 'input-snapshot.json').write_text(json.dumps(snapshot, indent=2), encoding='utf-8')
    lifecycle, result, code = None, {}, 1
    try:
        lifecycle = Lifecycle(spec, out)
        result = lifecycle.run()
        code = 0
    except Exception as error:
        result['error'] = str(error).replace(lifecycle.password, '<fixture-secret>') if lifecycle else str(error)
        if missing_prerequisite(error):
            code = 2
            result['status'] = 'UNAVAILABLE'
    finally:
        if lifecycle:
            result['teardown_errors'] = lifecycle.teardown()
            if result['teardown_errors']:
                code = 1
            (out / 'events.json').write_text(json.dumps(lifecycle.events, indent=2), encoding='utf-8')
        result.update({'exit': code, 'spec_sha256': sha(args.spec), 'approval_sha256': sha(args.approval),
                       'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                       'command': sys.argv, 'python': sys.version, 'duration_seconds': time.monotonic() - started,
                       'runtime_executed': bool(lifecycle and lifecycle.ids),
                       'input_manifest_sha256': snapshot['manifest_sha256'], 'head': snapshot['head'], 'branch': snapshot['branch']})
        (out / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        outputs = {p.relative_to(out).as_posix(): sha(p) for p in sorted(out.rglob('*')) if p.is_file()}
        (out / 'output-manifest.json').write_text(json.dumps({'excludes_only_self': True, 'files': outputs}, indent=2), encoding='utf-8')
    print(json.dumps({'exit': code, 'evidence': str(out)}))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
