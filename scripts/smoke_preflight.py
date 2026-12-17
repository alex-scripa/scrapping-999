#!/usr/bin/env python3
"""Offline only: read repository files, never Docker, DB, network, or .env."""
import argparse
import hashlib
import json
from pathlib import Path
from pathlib import PurePosixPath
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / 'scripts/smoke/fixture-contract.json'
TESTS = ['com.project.scrapping999.smoke.FixtureIngestionSmokeTest',
         'com.project.scrapping999.smoke.DiscoveryCleanupIsolationSmokeTest',
         'com.project.scrapping999.smoke.FixtureTablePaginationSmokeTest']
IMAGE = re.compile(r'sha256:[0-9a-f]{64}\Z')
SUPPLEMENT_COORDINATES = {
    'org/apache/maven/surefire/surefire-junit-platform/3.5.6': True,
    'org/apache/maven/surefire/common-java5/3.5.6': True,
    'org/apache/maven/surefire/surefire-providers/3.5.6': False,
    'org/junit/platform/junit-platform-engine/1.12.2': True,
    'org/junit/platform/junit-platform-launcher/1.12.2': True,
    'org/junit/platform/junit-platform-commons/1.12.2': True,
    'org/junit/platform/junit-platform-launcher/6.0.3': True,
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def no_links(path, root):
    """Refuse symlinks and Windows reparse points/junctions in every component."""
    candidates = [root]
    for part in path.relative_to(root).parts:
        candidates.append(candidates[-1] / part)
    for candidate in candidates:
        if candidate.is_symlink() or getattr(candidate.lstat(), 'st_file_attributes', 0) & 0x400:
            raise ValueError('supplement symlink/junction/reparse point forbidden')


def supplement_inputs(spec, root=ROOT):
    entry = spec.get('cache_supplement')
    if not entry:
        return []
    name = entry.get('manifest')
    versions = {'docs/evidence/fixture-cache-2026-10-30/supplement-manifest.json': 1,
                'docs/evidence/fixture-cache2-2026-10-30/supplement-manifest.json': 2}
    if name not in versions:
        raise ValueError('supplement manifest path is not the reviewed evidence path')
    no_links(root / name, root)
    if spec.get('files', {}).get(name) != sha(root / name):
        raise ValueError('supplement manifest identity differs')
    manifest = json.loads((root / name).read_text(encoding='utf-8'))
    relative = manifest.get('root', '')
    if manifest.get('version') != versions[name] or not re.fullmatch(r'runtime/smoke-cache-supplement/[0-9a-f]{24}/repository', relative):
        raise ValueError('supplement root must be exact owned runtime repository')
    base = root / relative
    if not base.resolve().is_relative_to(root.resolve()):
        raise ValueError('supplement root escapes workspace')
    no_links(base, root)
    cache_manifest = spec.get('images', {}).get('runner', {}).get('repository_manifest')
    image_files = json.loads((root / cache_manifest).read_text(encoding='utf-8')) if cache_manifest else {}
    result = []
    for path, digest in manifest.get('files', {}).items():
        pure = PurePosixPath(path)
        if '\\' in path or pure.is_absolute() or '..' in pure.parts or str(pure) != path:
            raise ValueError('supplement traversal/noncanonical path')
        parent = pure.parent.as_posix()
        if parent not in SUPPLEMENT_COORDINATES:
            raise ValueError('unlisted supplement coordinate')
        artifact, version = pure.parts[-3:-1]
        names = {'_remote.repositories', artifact + '-' + version + '.pom'}
        if SUPPLEMENT_COORDINATES[parent]:
            names.add(artifact + '-' + version + '.jar')
        if pure.name not in names:
            raise ValueError('unlisted supplement filename')
        if 'repository/' + path in image_files:
            raise ValueError('supplement must not overwrite pinned base cache')
        source = base / path
        no_links(source, root)
        if not source.is_file() or not re.fullmatch('[0-9a-f]{64}', digest) or sha(source) != digest:
            raise ValueError('supplement file missing/tampered: ' + path)
        result.append((source, path, digest))
    if not result or len(result) > (17 if manifest['version'] == 1 else 20):
        raise ValueError('supplement must contain bounded nonempty provider closure')
    actual = {p.relative_to(base).as_posix() for p in base.rglob('*') if p.is_file()}
    if actual != set(manifest['files']):
        raise ValueError('unlisted file in supplement directory')
    for path in base.rglob('*'):
        no_links(path, root)
    return result


def check(spec, root=ROOT):
    errors, unavailable = [], []
    if spec.get('version') != 1 or spec.get('tests') != TESTS:
        errors.append('contract version / exact selected tests differs')
    if spec.get('limits') != {'overall_seconds': 300, 'readiness_seconds': 120,
                              'context_seconds': 120, 'test_seconds': 30,
                              'teardown_seconds': 30}:
        errors.append('bounded deadlines differ')
    expected = spec.get('files', {})
    if not expected:
        errors.append('source/fixture manifest missing')
    for name, digest in expected.items():
        path = root / name
        if Path(name).is_absolute() or '..' in Path(name).parts or '.env' in Path(name).parts:
            errors.append('forbidden manifest path: ' + name)
        elif not path.resolve().is_relative_to(root.resolve()):
            errors.append('manifest path escapes repository')
        elif not path.is_file() or sha(path) != digest:
            errors.append('missing/changed source: ' + name)
    for path in (root / 'backend/src').rglob('*'):
        if path.is_file() and path.relative_to(root).as_posix() not in expected:
            errors.append('unmanifested backend input: ' + path.relative_to(root).as_posix())
    for kind in ('runner', 'postgres'):
        meta = spec.get('images', {}).get(kind, {})
        if not IMAGE.fullmatch(meta.get('id') or ''):
            unavailable.append(kind + ' immutable cached image ID unavailable')
        if meta.get('filesystem_identity_verified') is not True:
            unavailable.append(kind + ' binaries/cache/UID filesystem identity UNVERIFIED')
        identity = meta.get('offline_identity')
        if not isinstance(identity, str) or not re.fullmatch('[0-9a-f]{64}', identity):
            unavailable.append(kind + ' offline prerequisite evidence identity unavailable')
        evidence = meta.get('evidence_path')
        if not evidence or evidence not in expected or expected.get(evidence) != identity:
            unavailable.append(kind + ' exact prerequisite evidence unavailable')
    maven = spec.get('images', {}).get('runner', {}).get('maven_executable')
    if not isinstance(maven, str) or not maven.startswith('/root/.m2/wrapper/dists/') or not maven.endswith('/bin/mvn'):
        unavailable.append('exact cached Maven executable unavailable')
    if spec.get('docker_endpoint') != 'npipe:////./pipe/dockerDesktopLinuxEngine':
        errors.append('only reviewed local Docker named pipe is allowed')
    try:
        supplement_inputs(spec, root)
    except (OSError, ValueError, TypeError) as error:
        errors.append('cache supplement: ' + str(error))
    return {'status': 'FAIL' if errors else 'UNAVAILABLE' if unavailable else 'READY_FOR_SAFETY_REVIEW',
            'errors': errors, 'unavailable': unavailable,
            'runtime_executed': False, 'file_count': len(expected),
            'not_run': ['container binaries/Maven offline execution', 'TLS generation/listeners', 'backend/DB smoke'],
            'execution_requires': 'fresh independent safety review plus exact Coordinator grant; filesystem metadata is not runtime PASS'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec', type=Path, default=SPEC)
    parser.add_argument('--offline', action='store_true', help='explicit documentation; always offline')
    args = parser.parse_args(argv)
    try:
        result = check(json.loads(args.spec.read_text(encoding='utf-8')))
    except (OSError, ValueError, TypeError) as error:
        result = {'status': 'FAIL', 'errors': [str(error)], 'runtime_executed': False}
    print(json.dumps(result, indent=2))
    return 1 if result['status'] == 'FAIL' else 2 if result['status'] == 'UNAVAILABLE' else 0


if __name__ == '__main__':
    sys.exit(main())
