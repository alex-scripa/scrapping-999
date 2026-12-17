"""Offline guard tests. No actual Docker, application, JDBC or network."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import smoke_preflight as preflight
import run_fixture_smoke as runner


class SmokeGuardsTest(unittest.TestCase):
    def contract(self):
        return {'version': 1, 'tests': preflight.TESTS,
                'limits': {'overall_seconds': 300, 'readiness_seconds': 120, 'context_seconds': 120,
                           'test_seconds': 30, 'teardown_seconds': 30},
                'files': {'fixture.txt': preflight.sha(self.root / 'fixture.txt')},
                'images': {key: {'id': 'sha256:' + 'a' * 64, 'filesystem_identity_verified': True,
                                 'evidence_path': 'fixture.txt', 'offline_identity': preflight.sha(self.root / 'fixture.txt'),
                                 'maven_executable': '/root/.m2/wrapper/dists/cached/bin/mvn'} for key in ('runner', 'postgres')},
                'docker_endpoint': 'npipe:////./pipe/dockerDesktopLinuxEngine'}

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'fixture.txt').write_text('synthetic')

    def test_missing_cache_is_unavailable_without_any_process(self):
        spec = self.contract()
        spec['images']['runner']['filesystem_identity_verified'] = False
        spec['images']['runner']['offline_identity'] = None
        with patch('subprocess.run', side_effect=AssertionError('offline must never launch')):
            result = preflight.check(spec, self.root)
        self.assertEqual(result['status'], 'UNAVAILABLE')
        self.assertFalse(result['runtime_executed'])
        self.assertIn('UNVERIFIED', result['unavailable'][0])

    def test_changed_missing_escaping_env_and_extra_test_fail_closed(self):
        baseline = self.contract()
        for name in ('missing.txt', '../outside', '.env', '/absolute'):
            spec = copy.deepcopy(baseline)
            spec['files'][name] = 'a' * 64
            self.assertEqual(preflight.check(spec, self.root)['status'], 'FAIL', name)
        spec = copy.deepcopy(baseline)
        spec['tests'].append('UnreviewedSuite')
        self.assertEqual(preflight.check(spec, self.root)['status'], 'FAIL')
        (self.root / 'fixture.txt').write_text('changed')
        self.assertEqual(preflight.check(baseline, self.root)['status'], 'FAIL')

    def test_no_approval_never_calls_docker_even_with_ready_prerequisites(self):
        path = self.root / 'contract.json'
        path.write_text(json.dumps(self.contract()))
        with patch.object(runner, 'check', return_value={'status': 'READY_FOR_SAFETY_REVIEW', 'errors': [], 'unavailable': []}), \
                patch('subprocess.run', side_effect=AssertionError('no grant')), patch.object(runner, 'Lifecycle', side_effect=AssertionError('no grant')):
            self.assertEqual(runner.main(['--spec', str(path), '--execute']), 2)

    def test_host_environment_drops_config_proxies_credentials(self):
        with patch.dict('os.environ', {'PATH': '/bin', 'SYSTEMROOT': 'C:/Windows', 'DATABASE_URL': 'research',
                                     'HTTP_PROXY': 'remote', 'SPRING_CONFIG_IMPORT': '.env', 'DOCKER_HOST': 'tcp://remote',
                                     'JAVA_TOOL_OPTIONS': 'unsafe', 'MAVEN_OPTS': 'unsafe'}, clear=True):
            self.assertEqual(runner.host_environment(), {'PATH': '/bin', 'SYSTEMROOT': 'C:/Windows'})

    @staticmethod
    def inspect():
        return {'Image': 'sha256:' + 'a' * 64, 'Config': {'Labels': {runner.LABEL: 'token'}, 'User': ''},
                'NetworkSettings': {'Ports': {}}, 'Mounts': [],
                'HostConfig': {'NetworkMode': 'none', 'CapDrop': ['ALL'], 'SecurityOpt': ['no-new-privileges:true'],
                               'Memory': 512 * 1024**2, 'PidsLimit': 256}}

    def test_container_inspect_rejects_every_escape_before_start(self):
        safe = self.inspect()
        runner.validate_inspect(safe, safe['Image'], 'token', 'none')
        for key, value in {'NetworkMode': 'host', 'Privileged': True, 'PortBindings': {'5432': '5432'},
                           'Binds': ['/host:/work'], 'ExtraHosts': ['host.docker.internal:host-gateway'],
                           'Devices': ['device'], 'VolumesFrom': ['other'], 'Links': ['other'],
                           'PidMode': 'host', 'IpcMode': 'host', 'CapAdd': ['SYS_ADMIN'], 'CapDrop': [],
                           'SecurityOpt': [], 'Memory': 0, 'PidsLimit': 0}.items():
            bad = copy.deepcopy(safe); bad['HostConfig'][key] = value
            with self.assertRaises(AssertionError, msg=key):
                runner.validate_inspect(bad, safe['Image'], 'token', 'none')
        for mutate in (lambda d: d.update(Image='wrong'), lambda d: d['Config']['Labels'].clear(),
                       lambda d: d['Mounts'].append({'Type': 'bind', 'Destination': '/work'})):
            bad = copy.deepcopy(safe); mutate(bad)
            with self.assertRaises(AssertionError): runner.validate_inspect(bad, safe['Image'], 'token', 'none')

    def test_teardown_only_removes_exact_owned_ids_and_refuses_foreign_label(self):
        lifecycle = runner.Lifecycle.__new__(runner.Lifecycle)
        lifecycle.ids = {'runner': 'owned-id'}; lifecycle.token = 'owned'
        calls = []
        lifecycle.command = lambda args, **kwargs: calls.append(args)
        lifecycle.inspect = lambda cid, **kwargs: {'Id': cid, 'Config': {'Labels': {runner.LABEL: 'foreign'}}}
        self.assertEqual(len(lifecycle.teardown()), 1)
        self.assertEqual(calls, [])
        lifecycle.inspect = lambda cid, **kwargs: {'Id': cid, 'Config': {'Labels': {runner.LABEL: 'owned'}}}
        self.assertEqual(lifecycle.teardown(), [])
        self.assertEqual(calls, [['rm', '-f', 'owned-id']])

    def test_maven_failure_captures_sanitized_reports_and_preserves_original_failure(self):
        lifecycle = runner.Lifecycle.__new__(runner.Lifecycle)
        lifecycle.token = 'owned'; lifecycle.password = 'fixture-secret'; lifecycle.events = []
        lifecycle.out = self.root
        original = runner.DockerOperationError('exec', 'Tests run: 2, Failures: 0, Errors: 2, Skipped: 0')
        self.assertFalse(runner.missing_prerequisite(original))
        self.assertFalse(runner.missing_prerequisite(runner.DockerOperationError('exec', 'Tests run: 2, Errors: 2; fixture not found')))
        self.assertTrue(runner.missing_prerequisite(runner.DockerOperationError('exec', 'offline mode: artifact has not been downloaded')))
        def failed(*args, **kwargs): raise original
        lifecycle.execute = failed
        lifecycle.inspect = lambda cid: {'Id': cid, 'Config': {'Labels': {runner.LABEL: 'owned'}}}
        captured = []
        def cp(args):
            captured.append(args)
            (Path(args[-1]) / 'TEST-failure.xml').write_text('<testsuite errors="2">fixture-secret</testsuite>')
        lifecycle.command = cp
        directory = self.root / 'reports'
        with self.assertRaises(runner.DockerOperationError) as result:
            lifecycle.execute_with_reports('exact-owned-id', ['maven'], directory, 30)
        self.assertIs(result.exception, original)
        self.assertEqual(len(captured), 1)
        self.assertNotIn('fixture-secret', (directory / 'TEST-failure.xml').read_text())
        lifecycle.inspect = lambda cid: {'Id': cid, 'Config': {'Labels': {runner.LABEL: 'foreign'}}}
        captured.clear()
        with self.assertRaises(runner.DockerOperationError) as result:
            lifecycle.execute_with_reports('exact-owned-id', ['maven'], self.root / 'foreign', 30)
        self.assertIs(result.exception, original)
        self.assertEqual(captured, [])
        self.assertTrue(lifecycle.events[-1]['artifact_capture_error'])

    def test_partial_copy_failure_still_sanitizes_every_owned_partial_report(self):
        lifecycle = runner.Lifecycle.__new__(runner.Lifecycle)
        lifecycle.token = 'owned'; lifecycle.password = 'fixture-secret'; lifecycle.events = []; lifecycle.out = self.root
        original = runner.DockerOperationError('exec', 'main test errors2')
        def failed(*args, **kwargs): raise original
        lifecycle.execute = failed
        lifecycle.inspect = lambda cid: {'Id': cid, 'Config': {'Labels': {runner.LABEL: 'owned'}}}
        def partial(args):
            folder = Path(args[-1]); (folder / 'TEST-partial.xml').write_bytes(b'fixture-secret')
            (folder / 'nested').mkdir(); (folder / 'nested/partial.txt').write_bytes(b'fixture-secret')
            raise runner.DockerOperationError('cp', 'partial-copy-failure')
        lifecycle.command = partial
        folder = self.root / 'partial'
        with self.assertRaises(runner.DockerOperationError) as result:
            lifecycle.execute_with_reports('exact-id', [], folder, 30)
        self.assertIs(result.exception, original)
        for path in folder.rglob('*'):
            if path.is_file(): self.assertNotIn(b'fixture-secret', path.read_bytes())
        self.assertIn('Docker operation failed: cp', lifecycle.events[-1]['artifact_capture_error'])

    def test_redaction_write_failure_unlinks_only_exact_owned_artifact(self):
        lifecycle = runner.Lifecycle.__new__(runner.Lifecycle)
        lifecycle.token = 'owned'; lifecycle.password = 'fixture-secret'; lifecycle.events = []; lifecycle.out = self.root
        original = runner.DockerOperationError('exec', 'main test errors2')
        def failed(*args, **kwargs): raise original
        lifecycle.execute = failed
        lifecycle.inspect = lambda cid: {'Id': cid, 'Config': {'Labels': {runner.LABEL: 'owned'}}}
        folder = self.root / 'redaction'
        def cp(args): (Path(args[-1]) / 'TEST-partial.xml').write_bytes(b'fixture-secret')
        lifecycle.command = cp
        outside = self.root / 'outside.txt'; outside.write_bytes(b'outside unchanged')
        real_write = Path.write_bytes
        def fail_redaction(path, data):
            if path.name == 'TEST-partial.xml' and data != b'fixture-secret':
                raise OSError('redaction-write-failed')
            return real_write(path, data)
        with patch.object(Path, 'write_bytes', fail_redaction):
            with self.assertRaises(runner.DockerOperationError) as result:
                lifecycle.execute_with_reports('exact-id', [], folder, 30)
        self.assertIs(result.exception, original)
        self.assertFalse((folder / 'TEST-partial.xml').exists())
        self.assertEqual(outside.read_bytes(), b'outside unchanged')
        self.assertTrue(any('artifact_redaction_error' in event for event in lifecycle.events))
        self.assertTrue(any('artifact_capture_error' in event for event in lifecycle.events))

    def test_junit_requires_every_selected_test_executed_zero_skipped(self):
        for name in preflight.TESTS:
            (self.root / ('TEST-' + name + '.xml')).write_text(f'<testsuite name="{name}" tests="1" failures="0" errors="0" skipped="0"/>')
        self.assertEqual(runner.junit_totals(self.root, preflight.TESTS)['tests'], len(preflight.TESTS))
        path = self.root / ('TEST-' + preflight.TESTS[0] + '.xml')
        path.write_text(path.read_text().replace('skipped="0"', 'skipped="1"'))
        with self.assertRaises(AssertionError): runner.junit_totals(self.root, preflight.TESTS)

    def supplement(self):
        relative = 'org/apache/maven/surefire/surefire-junit-platform/3.5.6/surefire-junit-platform-3.5.6.jar'
        base = self.root / ('runtime/smoke-cache-supplement/' + 'a' * 24 + '/repository')
        file = base / relative
        file.parent.mkdir(parents=True)
        file.write_bytes(b'cached fixture')
        manifest = self.root / 'docs/evidence/fixture-cache-2026-10-30/supplement-manifest.json'
        manifest.parent.mkdir(parents=True)
        content = {'version': 1, 'root': base.relative_to(self.root).as_posix(), 'files': {relative: preflight.sha(file)}}
        manifest.write_text(json.dumps(content))
        spec = self.contract()
        spec['cache_supplement'] = {'manifest': manifest.relative_to(self.root).as_posix()}
        spec['files'][manifest.relative_to(self.root).as_posix()] = preflight.sha(manifest)
        return spec, manifest, content, file

    def test_supplement_only_exact_verified_cached_paths(self):
        spec, manifest, content, file = self.supplement()
        self.assertEqual(len(preflight.supplement_inputs(spec, self.root)), 1)
        file.write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError, 'tampered'):
            preflight.supplement_inputs(spec, self.root)

    def test_supplement_v2_accepts_exact_runtime_launcher_version_only(self):
        spec, old_manifest, content, file = self.supplement()
        name = 'docs/evidence/fixture-cache2-2026-10-30/supplement-manifest.json'
        manifest = self.root / name
        manifest.parent.mkdir(parents=True)
        base = self.root / content['root']
        relative = 'org/junit/platform/junit-platform-launcher/6.0.3/junit-platform-launcher-6.0.3.jar'
        target = base / relative; target.parent.mkdir(parents=True); target.write_bytes(b'existing cache fixture')
        content['version'] = 2; content['files'][relative] = preflight.sha(target)
        manifest.write_text(json.dumps(content)); spec['cache_supplement']['manifest'] = name
        spec['files'][name] = preflight.sha(manifest)
        self.assertEqual(len(preflight.supplement_inputs(spec, self.root)), 2)
        for bad in (relative.replace('6.0.3', '6.0.4'), relative.replace('launcher', 'arbitrary')):
            content['files'][bad] = content['files'].pop(relative)
            manifest.write_text(json.dumps(content)); spec['files'][name] = preflight.sha(manifest)
            with self.assertRaisesRegex(ValueError, 'unlisted supplement coordinate'):
                preflight.supplement_inputs(spec, self.root)
            content['files'][relative] = content['files'].pop(bad)

    def test_supplement_rejects_traversal_arbitrary_host_unlisted_files_and_junctions(self):
        spec, manifest, content, file = self.supplement()
        for root in ('C:/Users/alexc/.m2/repository', '../outside', 'runtime/other'):
            bad = copy.deepcopy(content); bad['root'] = root
            manifest.write_text(json.dumps(bad)); spec['files'][manifest.relative_to(self.root).as_posix()] = preflight.sha(manifest)
            with self.assertRaises(ValueError): preflight.supplement_inputs(spec, self.root)
        for path in ('../outside.jar', '/outside.jar', 'C:\\outside.jar', 'other/arbitrary.jar'):
            bad = copy.deepcopy(content); bad['files'] = {path: 'a' * 64}
            manifest.write_text(json.dumps(bad)); spec['files'][manifest.relative_to(self.root).as_posix()] = preflight.sha(manifest)
            with self.assertRaises(ValueError): preflight.supplement_inputs(spec, self.root)
        manifest.write_text(json.dumps(content)); spec['files'][manifest.relative_to(self.root).as_posix()] = preflight.sha(manifest)
        extra = file.parent / 'unlisted.jar'; extra.write_bytes(b'bad')
        with self.assertRaisesRegex(ValueError, 'unlisted file'): preflight.supplement_inputs(spec, self.root)
        extra.unlink()
        base_manifest = self.root / 'image-cache.json'
        base_manifest.write_text(json.dumps({'repository/' + next(iter(content['files'])): 'a' * 64}))
        spec['images']['runner']['repository_manifest'] = base_manifest.relative_to(self.root).as_posix()
        with self.assertRaisesRegex(ValueError, 'overwrite'): preflight.supplement_inputs(spec, self.root)
        del spec['images']['runner']['repository_manifest']
        original = Path.lstat
        def reparse(path, *args, **kwargs):
            if path == file.parent:
                class Junction:
                    st_file_attributes = 0x400
                return Junction()
            return original(path, *args, **kwargs)
        with patch.object(Path, 'lstat', reparse):
            with self.assertRaisesRegex(ValueError, 'junction'): preflight.supplement_inputs(spec, self.root)


if __name__ == '__main__':
    unittest.main()
