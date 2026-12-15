import json

import pytest

from downgrade_schema import load_template_compatibility_overrides, process_directory


def test_template_and_variant_compatibility_overrides_are_merged(tmp_path):
    templates = tmp_path / "src_data"
    sim_templates = templates / "lmu"
    sim_templates.mkdir(parents=True)
    template = {
        "_downgradeOverrides": {"v2.0.0": {"ledColor": ["official"]}},
        "variants": [{
            "fileName": "car.json",
            "_downgradeOverrides": {"v2.0.0": {"carClass": "LEGACY"}},
        }],
    }
    (sim_templates / "car.jsonc").write_text(json.dumps(template), encoding="utf-8")

    result = load_template_compatibility_overrides(templates)

    assert result == {
        "lmu/car.json": {
            "set": {
                "ledColor": ["official"],
                "carClass": "LEGACY",
            }
        }
    }


def test_process_directory_aborts_without_deleting_existing_profile_on_error(tmp_path):
    src_dir = tmp_path / "data"
    dest_dir = tmp_path / "down_data"
    (src_dir / "iracing").mkdir(parents=True)
    (dest_dir / "iracing").mkdir(parents=True)

    # Simulate an upstream source file with a trailing comma (invalid JSON).
    (src_dir / "iracing" / "car.json").write_text(
        '{"carName": "Car", "carId": "car",}\n',
        encoding="utf-8",
    )

    existing_profile = dest_dir / "iracing" / "car.json"
    existing_profile_text = '{"carName": "Car", "carId": "car"}\n'
    existing_profile.write_text(existing_profile_text, encoding="utf-8")

    existing_manifest = dest_dir / "manifest.json"
    existing_manifest_text = '{"iracing": [{"carId": "car", "carName": "Car"}]}\n'
    existing_manifest.write_text(existing_manifest_text, encoding="utf-8")

    with pytest.raises(RuntimeError):
        process_directory(src_dir, dest_dir)

    assert existing_profile.exists()
    assert existing_profile.read_text(encoding="utf-8") == existing_profile_text
    assert existing_manifest.read_text(encoding="utf-8") == existing_manifest_text
