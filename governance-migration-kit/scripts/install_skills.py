#!/usr/bin/env python3
"""Safe, opt-in skill installer. Dry-run by default. No overwrites."""
import argparse
import shutil
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', default='.', help='target project root')
    ap.add_argument('--apply', action='store_true', help='copy (default: dry-run)')
    args = ap.parse_args()
    kit = Path(__file__).resolve().parents[1]
    repo = Path(args.repo).resolve()
    if not (repo / '.git').exists():
        # Worktrees may contain a .git file; .exists covers it.
        print('ERROR: --repo must identify a Git worktree root containing .git')
        return 2
    items = sorted((kit / 'skills').glob('*/SKILL.md'))
    if not items:
        print('ERROR: kit has no skills')
        return 2
    problems = []
    for src in items:
        dst = repo / '.agents' / 'skills' / src.parent.name / 'SKILL.md'
        if dst.exists():
            identical = dst.read_bytes() == src.read_bytes()
            if not identical:
                problems.append(f'CONFLICT: {dst.relative_to(repo)}')
            else:
                print(f'SAME: {dst.relative_to(repo)}')
        elif dst.parent.exists() and dst.parent.is_symlink():
            problems.append(f'SYMLINK: {dst.parent}')
        else:
            print(f'{"COPY" if args.apply else "PLAN"}: {dst.relative_to(repo)}')
    if problems:
        print('\n'.join(problems))
        print('Resolve conflicts manually; no changes made.')
        return 1
    if args.apply:
        for src in items:
            dst = repo / '.agents' / 'skills' / src.parent.name / 'SKILL.md'
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        print('Skills copied. Merge templates/AGENTS.addendum.md into AGENTS.md manually.')
    else:
        print('Dry run only; use --apply to copy. Existing files are never overwritten.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
