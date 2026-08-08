#!/usr/bin/env python3
"""Generate minimal v2.0.0 compatibility overrides from an official checkout."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


SKIPPED_FILES = {"manifest.json", "car-classes.json"}


def load(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle)
    if not isinstance(value, dict):
        raise ValueError(f"Expected an object in {path}")
    return value


def build_overrides(reference_dir: Path, generated_dir: Path) -> dict[str, Any]:
    profiles: dict[str, Any] = {}
    for reference_path in sorted(reference_dir.rglob("*.json")):
        if reference_path.name in SKIPPED_FILES:
            continue
        relative = reference_path.relative_to(reference_dir)
        generated_path = generated_dir / relative
        if not generated_path.is_file():
            raise FileNotFoundError(f"Generated profile is missing: {relative.as_posix()}")

        reference = load(reference_path)
        generated = load(generated_path)
        keys_to_set = {
            key: value
            for key, value in reference.items()
            if key not in generated or generated[key] != value
        }
        keys_to_remove = sorted(key for key in generated if key not in reference)
        if keys_to_set or keys_to_remove:
            entry: dict[str, Any] = {}
            if keys_to_set:
                entry["set"] = keys_to_set
            if keys_to_remove:
                entry["remove"] = keys_to_remove
            profiles[relative.as_posix()] = entry

    return {
        "_description": (
            "Generated compatibility values that preserve official v2.0.0 tuning while "
            "the primary templates retain vHH3.0 features. Regenerate with scripts/reconcile_upstream.py."
        ),
        "profiles": profiles,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference_dir", type=Path, help="Official upstream data directory")
    parser.add_argument("generated_dir", type=Path, help="Freshly downgraded data directory")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).parent.parent / "src_data" / "upstream_v2_overrides.json",
    )
    args = parser.parse_args()

    document = build_overrides(args.reference_dir, args.generated_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(document, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    print(f"Wrote {len(document['profiles'])} compatibility override(s) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
