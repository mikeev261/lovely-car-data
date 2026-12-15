#!/usr/bin/env python3
"""Verify generated v2.0.0 compatibility profiles against an official checkout."""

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


def profile_paths(root: Path) -> dict[str, Path]:
    return {
        path.relative_to(root).as_posix(): path
        for path in root.rglob("*.json")
        if path.name not in SKIPPED_FILES
    }


def find_differences(reference_dir: Path, generated_dir: Path) -> dict[str, dict[str, Any]]:
    reference_paths = profile_paths(reference_dir)
    generated_paths = profile_paths(generated_dir)
    differences: dict[str, dict[str, Any]] = {}

    for relative_path in sorted(reference_paths.keys() | generated_paths.keys()):
        reference_path = reference_paths.get(relative_path)
        generated_path = generated_paths.get(relative_path)
        if reference_path is None:
            differences[relative_path] = {"status": "unexpected generated profile"}
            continue
        if generated_path is None:
            differences[relative_path] = {"status": "missing generated profile"}
            continue

        reference = load(reference_path)
        generated = load(generated_path)
        keys_to_set = {
            key: value
            for key, value in reference.items()
            if key not in generated or generated[key] != value
        }
        keys_to_remove = sorted(key for key in generated if key not in reference)
        if keys_to_set or keys_to_remove:
            differences[relative_path] = {
                "set": keys_to_set,
                "remove": keys_to_remove,
            }

    return differences


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference_dir", type=Path, help="Official upstream data directory")
    parser.add_argument("generated_dir", type=Path, help="Generated compatibility directory")
    args = parser.parse_args()

    differences = find_differences(args.reference_dir, args.generated_dir)
    if not differences:
        print("Compatibility profiles match official upstream data.")
        return 0

    print(f"Found {len(differences)} compatibility difference(s):")
    for relative_path, difference in differences.items():
        status = difference.get("status")
        if status:
            print(f"- {relative_path}: {status}")
            continue
        changed_keys = sorted(difference.get("set", {}))
        removed_keys = difference.get("remove", [])
        details = []
        if changed_keys:
            details.append(f"different/missing keys: {', '.join(changed_keys)}")
        if removed_keys:
            details.append(f"unexpected keys: {', '.join(removed_keys)}")
        print(f"- {relative_path}: {'; '.join(details)}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
