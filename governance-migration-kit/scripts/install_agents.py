#!/usr/bin/env python3
"""Safely install project-scoped Codex role definitions. Dry-run default.

Copies kit/agents/*.toml to repo/.codex/agents/*.toml. Existing non-identical
files are an atomic conflict: no files copied. Never edits .codex/config.toml.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import shutil
import tomllib


def install(repo: Path, kit: Path, apply: bool) -> int:
    repo = repo.resolve()
    kit = kit.resolve()
    if not (repo / '.git').exists():
        print('ERROR: --repo must point at a Git worktree root (including .git files).')
        return 2
    sources = sorted((kit / 'agents').glob('*.toml'))
    if not sources:
        print('ERROR: no agent TOML files found in kit.')
        return 2
    invalid = []
    for source in sources:
        try:
            data = tomllib.loads(source.read_text(encoding='utf-8'))
            if any(not isinstance(data.get(k), str) or not data[k].strip() for k in ('name','description','developer_instructions')):
                raise ValueError('missing required name/description/developer_instructions')
            if data['name'] != source.stem:
                raise ValueError('TOML name differs from filename')
        except (ValueError, OSError) as e:
            invalid.append(f'INVALID {source.name}: {e}')
    if invalid:
        print('\n'.join(invalid));return 2
    target = repo / '.codex' / 'agents'
    for parent in (repo / '.codex', target):
        if parent.is_symlink():
            print('ERROR: symlinked destination directory: ' + str(parent))
            return 1
    clashes=[]
    for src in sources:
        dst=target/src.name
        if dst.is_symlink():
            clashes.append(f'CONFLICT SYMLINK: {dst.relative_to(repo)}')
        elif dst.exists() and (not dst.is_file() or dst.read_bytes()!=src.read_bytes()):
            clashes.append(f'CONFLICT: {dst.relative_to(repo)}')
        else:
            print(f'{"SAME" if dst.exists() else "COPY" if apply else "PLAN"}: {dst.relative_to(repo)}')
    if clashes:
        print('\n'.join(clashes));print('No changes applied. Merge manually or resolve conflicts first.');return 1
    if apply:
        target.mkdir(parents=True,exist_ok=True)
        for src in sources:
            dst=target/src.name
            if not dst.exists():shutil.copy2(src,dst)
        print('Installed project-scoped Codex agents. Existing .codex/config.toml untouched.')
    else:
        print('Dry run only. Re-run with --apply after reviewing this list.')
    return 0


def main() -> int:
    p=argparse.ArgumentParser()
    p.add_argument('--repo',default='.')
    p.add_argument('--apply',action='store_true')
    args=p.parse_args()
    return install(Path(args.repo),Path(__file__).resolve().parents[1],args.apply)

if __name__=='__main__':
    raise SystemExit(main())
