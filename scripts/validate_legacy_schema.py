#!/usr/bin/env python3
"""Strictly validate downgraded data as Lovely Car Data v2.0.0."""

from __future__ import annotations

import sys
from pathlib import Path

from validate_schema import validate_paths


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python validate_legacy_schema.py <file-or-directory> [...]", file=sys.stderr)
        return 2
    paths = [Path(value) for value in sys.argv[1:]]
    failures = validate_paths(paths, "v2.0.0")
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    print("Legacy schema validation passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
