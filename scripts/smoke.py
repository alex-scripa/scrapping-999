#!/usr/bin/env python3
"""Portable adapter. No arguments means offline, fail-closed preflight."""
from run_fixture_smoke import main

if __name__ == '__main__':
    raise SystemExit(main())
