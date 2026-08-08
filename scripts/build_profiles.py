#!/usr/bin/env python3
"""Transactionally compile JSONC templates into generated LMU profiles."""

from __future__ import annotations

import copy
import json
import os
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any

import format_json


class ProfileBuildError(RuntimeError):
    pass


def load_jsonc(filepath: str | Path) -> dict[str, Any]:
    with open(filepath, "r", encoding="utf-8") as handle:
        content = handle.read()
    content = re.sub(
        r'("(?:\\"|[^"])*")|//.*',
        lambda match: match.group(1) if match.group(1) else "",
        content,
    )
    value = json.loads(content)
    if not isinstance(value, dict):
        raise ValueError("template root must be an object")
    return value


def _expand_rpm_generators(profile: dict[str, Any]) -> None:
    led_count = profile.get("ledNumber", 10)
    for gear_map in profile.get("ledRpm", []):
        if not isinstance(gear_map, dict):
            continue
        for key in [name for name in gear_map if name.startswith("//")]:
            del gear_map[key]
        for gear, value in list(gear_map.items()):
            if not isinstance(value, dict) or "redline" not in value or "step" not in value:
                continue
            redline = value["redline"]
            step = value["step"]
            direction = value.get("direction", "left-to-right")
            base_array = [0] * led_count
            if direction == "left-to-right":
                for index in range(led_count):
                    base_array[index] = int(round(redline - (led_count - 1 - index) * step))
            elif direction == "right-to-left":
                for index in range(led_count):
                    base_array[index] = int(round(redline - index * step))
            elif direction == "outside-in":
                max_distance = (led_count - 1) // 2
                for index in range(led_count):
                    distance = min(index, led_count - 1 - index)
                    base_array[index] = int(round(redline - (max_distance - distance) * step))
            elif direction == "inside-out":
                for index in range(led_count):
                    distance = min(index, led_count - 1 - index)
                    base_array[index] = int(round(redline - distance * step))
            else:
                raise ProfileBuildError(f"unsupported RPM generator direction {direction!r} for gear {gear!r}")
            gear_map[gear] = [redline] + base_array


def build_profiles(src_base_dir: str | Path, out_base_dir: str | Path) -> int:
    src_dir = Path(src_base_dir).resolve() / "lmu"
    out_base = Path(out_base_dir).resolve()
    out_dir = out_base / "lmu"
    if not src_dir.is_dir():
        raise ProfileBuildError(f"source directory does not exist: {src_dir}")
    if out_dir.parent != out_base or out_dir.name != "lmu":
        raise ProfileBuildError(f"refusing unexpected output directory: {out_dir}")

    out_base.mkdir(parents=True, exist_ok=True)
    temporary_dir = Path(tempfile.mkdtemp(prefix=".lmu-build-", dir=out_base))
    generated_by: dict[str, str] = {}
    try:
        for template_path in sorted(src_dir.glob("*.jsonc"), key=lambda path: path.name):
            try:
                template = load_jsonc(template_path)
            except (OSError, json.JSONDecodeError, ValueError) as error:
                raise ProfileBuildError(f"could not parse {template_path.name}: {error}") from error

            variants = template.pop("variants", None)
            if not isinstance(variants, list):
                raise ProfileBuildError(f"{template_path.name}: 'variants' must be an array")
            # Compatibility metadata belongs to the source template, not the
            # runtime profile. The downgrade step reads it directly from
            # src_data when producing the legacy tree.
            template.pop("_downgradeOverrides", None)
            for variant_index, variant in enumerate(variants):
                location = f"{template_path.name} variant {variant_index + 1}"
                if not isinstance(variant, dict):
                    raise ProfileBuildError(f"{location}: variant must be an object")
                output_name = variant.get("fileName")
                if not isinstance(output_name, str) or not output_name.endswith(".json"):
                    raise ProfileBuildError(f"{location}: missing or invalid fileName")
                if Path(output_name).name != output_name:
                    raise ProfileBuildError(f"{location}: fileName must not contain a path")
                if output_name in generated_by:
                    raise ProfileBuildError(
                        f"duplicate output {output_name!r}: {generated_by[output_name]} and {location}"
                    )
                generated_by[output_name] = location

                profile = copy.deepcopy(template)
                profile.update(
                    {
                        key: copy.deepcopy(value)
                        for key, value in variant.items()
                        if key not in {"fileName", "_downgradeOverrides"}
                    }
                )
                _expand_rpm_generators(profile)
                output_path = temporary_dir / output_name
                output_path.write_text(format_json.format_car_profile(profile), encoding="utf-8")

        if out_dir.exists():
            shutil.rmtree(out_dir)
        temporary_dir.replace(out_dir)
    except Exception:
        if temporary_dir.exists():
            shutil.rmtree(temporary_dir)
        raise

    print(f"Successfully built {len(generated_by)} profiles in {out_dir}")
    return len(generated_by)


def main() -> int:
    project_root = Path(__file__).resolve().parent.parent
    try:
        build_profiles(project_root / "src_data", project_root / "data")
    except ProfileBuildError as error:
        print(f"Profile build failed: {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
