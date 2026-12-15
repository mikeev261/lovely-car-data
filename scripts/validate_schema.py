#!/usr/bin/env python3
"""Validate generated Lovely Car Data profiles for v2.0.0 or vHH3.0."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Iterable


ARGB_PATTERN = re.compile(r"^#[0-9A-Fa-f]{8}$")
RPM_RANGE_PATTERN = re.compile(r"^-?\d+(?:\.\d+)?--?\d+(?:\.\d+)?$")
SKIPPED_FILENAMES = {"manifest.json", "car-classes.json"}
LEGACY_FORBIDDEN_KEYS = {"statusLeds", "shiftPoint", "variants", "_downgradeOverrides"}


class DuplicateKeyError(ValueError):
    pass


def _object_without_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(f"duplicate key {key!r}")
        result[key] = value
    return result


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        value = json.load(handle, object_pairs_hook=_object_without_duplicates)
    if not isinstance(value, dict):
        raise ValueError("top-level JSON value must be an object")
    return value


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _valid_argb(value: Any) -> bool:
    return isinstance(value, str) and ARGB_PATTERN.fullmatch(value) is not None


def _validate_status_leds(data: dict[str, Any], led_number: int, errors: list[str]) -> None:
    rules = data.get("statusLeds", [])
    if not isinstance(rules, list):
        errors.append("'statusLeds' must be an array")
        return
    for index, rule in enumerate(rules):
        prefix = f"statusLeds[{index}]"
        if not isinstance(rule, dict):
            errors.append(f"{prefix} must be an object")
            continue
        if not rule.get("event") and not rule.get("property"):
            errors.append(f"{prefix} must define 'event' or 'property'")
        leds = rule.get("leds")
        if not isinstance(leds, list) or not leds:
            errors.append(f"{prefix}.leds must be a non-empty array")
        elif any(not isinstance(item, int) or isinstance(item, bool) or item < 0 or item >= led_number for item in leds):
            errors.append(f"{prefix}.leds contains an index outside 0..{led_number - 1}")
        if not _valid_argb(rule.get("color")):
            errors.append(f"{prefix}.color must be a #AARRGGBB value")
        if "blink" in rule and not isinstance(rule["blink"], bool):
            errors.append(f"{prefix}.blink must be boolean")
        if "operator" in rule and rule["operator"] not in {">", "<", ">=", "<=", "==", "!="}:
            errors.append(f"{prefix}.operator is not supported")
        if "value" in rule and not _is_number(rule["value"]):
            errors.append(f"{prefix}.value must be numeric")


def validate_profile(data: dict[str, Any], required_schema: str | None = None) -> list[str]:
    errors: list[str] = []
    schema = data.get("_schemaVersion", "v2.0.0")
    if required_schema and schema != required_schema:
        errors.append(f"schema is {schema!r}; expected {required_schema!r}")
    if schema not in {"v2.0.0", "vHH3.0"}:
        errors.append(f"unsupported schema {schema!r}")
        return errors

    for field in ("carName", "carId"):
        if not isinstance(data.get(field), str) or not data[field].strip():
            errors.append(f"'{field}' must be a non-empty string")
    if schema == "vHH3.0" and "carClass" in data and (
        not isinstance(data["carClass"], str) or not data["carClass"].strip()
    ):
        errors.append("'carClass' must be a non-empty string when present")

    led_number = data.get("ledNumber")
    if not isinstance(led_number, int) or isinstance(led_number, bool) or led_number <= 0:
        errors.append("'ledNumber' must be a positive integer")
        return errors

    colors = data.get("ledColor")
    if not isinstance(colors, list):
        errors.append("'ledColor' must be an array")
        colors = []

    if schema == "v2.0.0":
        forbidden = sorted(
            key for key in data
            if key in LEGACY_FORBIDDEN_KEYS or (key.startswith("redline") and key != "redlineBlinkInterval")
        )
        if forbidden:
            errors.append(f"legacy profile contains custom keys: {', '.join(forbidden)}")
        for index, color in enumerate(colors):
            if not isinstance(color, str) or not color:
                errors.append(f"ledColor[{index}] must be a non-empty color string")
        blink = data.get("redlineBlinkInterval")
        if not isinstance(blink, int) or isinstance(blink, bool) or blink < 0:
            errors.append("'redlineBlinkInterval' must be a non-negative integer")
    else:
        if len(colors) < led_number + 1:
            errors.append(f"'ledColor' has {len(colors)} values; expected at least {led_number + 1}")
        stage_count = max(1, len(colors) - led_number)
        for index, color in enumerate(colors):
            if _valid_argb(color):
                continue
            if index >= stage_count or not isinstance(color, str):
                errors.append(f"ledColor[{index}] must be a #AARRGGBB value or a redline-stage alias")
                continue
            pattern = data.get(color)
            if not isinstance(pattern, list) or len(pattern) != led_number or not all(_valid_argb(item) for item in pattern):
                errors.append(f"redline alias {color!r} must contain {led_number} #AARRGGBB values")
        blink = data.get("redlineBlinkInterval")
        intervals = blink if isinstance(blink, list) else [blink]
        if not intervals or any(not isinstance(item, int) or isinstance(item, bool) or item < 0 for item in intervals):
            errors.append("'redlineBlinkInterval' must be a non-negative integer or integer array")
        elif len(intervals) not in {1, stage_count}:
            errors.append(f"blink interval count is {len(intervals)}; expected 1 or {stage_count}")
        _validate_status_leds(data, led_number, errors)

    rpm_groups = data.get("ledRpm")
    if not isinstance(rpm_groups, list) or len(rpm_groups) != 1 or not isinstance(rpm_groups[0], dict):
        errors.append("'ledRpm' must contain exactly one gear-map object")
        return errors

    expected_length = len(colors)
    for gear, rpms in rpm_groups[0].items():
        if not isinstance(rpms, list):
            errors.append(f"ledRpm[{gear!r}] must be an array")
            continue
        if schema == "vHH3.0" and len(rpms) != expected_length:
            errors.append(f"ledRpm[{gear!r}] has {len(rpms)} values; expected {expected_length}")
        for index, value in enumerate(rpms):
            valid = _is_number(value)
            if schema == "vHH3.0" and isinstance(value, str):
                valid = RPM_RANGE_PATTERN.fullmatch(value) is not None
            if not valid:
                errors.append(f"ledRpm[{gear!r}][{index}] is not a supported RPM value")
    return errors


def iter_profiles(paths: Iterable[Path]) -> Iterable[Path]:
    for path in paths:
        if path.is_dir():
            yield from sorted(
                item for item in path.rglob("*.json")
                if item.name not in SKIPPED_FILENAMES and "log" not in item.parts
            )
        elif path.suffix.lower() == ".json" and path.name not in SKIPPED_FILENAMES:
            yield path


def validate_paths(paths: Iterable[Path], required_schema: str | None = None) -> list[str]:
    failures: list[str] = []
    for path in iter_profiles(paths):
        try:
            profile = load_json(path)
            errors = validate_profile(profile, required_schema)
        except (OSError, json.JSONDecodeError, ValueError) as error:
            errors = [str(error)]
        failures.extend(f"{path}: {error}" for error in errors)
    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="+", type=Path, help="Profile files or directories")
    parser.add_argument("--schema", choices=("v2.0.0", "vHH3.0"), help="Require one schema version")
    args = parser.parse_args()
    failures = validate_paths(args.paths, args.schema)
    if failures:
        print("\n".join(failures), file=sys.stderr)
        return 1
    count = sum(1 for _ in iter_profiles(args.paths))
    print(f"Validated {count} profile(s){f' as {args.schema}' if args.schema else ''}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
