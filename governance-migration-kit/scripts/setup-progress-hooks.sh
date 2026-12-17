#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
cd "$ROOT"
SOURCE="governance-migration-kit/scripts/pre-commit"
TARGET=".githooks/pre-commit"
if [ ! -f "$SOURCE" ]; then echo "Missing: $SOURCE" >&2; exit 1; fi
ACTIVE="$(git config --get core.hooksPath || true)"
if [ -n "$ACTIVE" ] && [ "$ACTIVE" != '.githooks' ]; then
  echo "Existing core.hooksPath=$ACTIVE. Manual merge required; no changes made." >&2; exit 1
fi
if [ -e "$TARGET" ]; then
  if ! cmp -s "$SOURCE" "$TARGET"; then
    echo "$TARGET exists and differs. Merge manually; no changes made." >&2; exit 1
  fi
else
  if [ -z "$ACTIVE" ] && [ -e "$(git rev-parse --git-path hooks/pre-commit)" ]; then
    echo "Existing Git default pre-commit hook detected. Manual merge required." >&2; exit 1
  fi
  mkdir -p .githooks; cp "$SOURCE" "$TARGET"; chmod +x "$TARGET"
fi
git config core.hooksPath .githooks
echo 'Configured core.hooksPath=.githooks (after conflict checks)'
