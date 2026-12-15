import json

import pytest

from build_profiles import ProfileBuildError, build_profiles


def write_template(path, variants):
    path.write_text(
        json.dumps(
            {
                "_schemaVersion": "v2.0.0",
                "carClass": "TEST",
                "ledNumber": 1,
                "redlineBlinkInterval": 0,
                "ledColor": ["#FFFF0000", "#FF00FF00"],
                "ledRpm": [{"1": [7000, 6000]}],
                "variants": variants,
            }
        ),
        encoding="utf-8",
    )


def test_duplicate_output_is_rejected_without_destroying_previous_build(tmp_path):
    source = tmp_path / "src_data" / "lmu"
    output = tmp_path / "data"
    source.mkdir(parents=True)
    (output / "lmu").mkdir(parents=True)
    previous = output / "lmu" / "previous.json"
    previous.write_text("last good build", encoding="utf-8")
    variant = {"carName": "Car", "carId": "car", "fileName": "car.json"}
    write_template(source / "one.jsonc", [variant])
    write_template(source / "two.jsonc", [variant])

    with pytest.raises(ProfileBuildError, match="duplicate output"):
        build_profiles(source.parent, output)

    assert previous.read_text(encoding="utf-8") == "last good build"


def test_generator_direction_is_validated(tmp_path):
    source = tmp_path / "src_data" / "lmu"
    output = tmp_path / "data"
    source.mkdir(parents=True)
    write_template(
        source / "invalid.jsonc",
        [{
            "carName": "Car",
            "carId": "car",
            "fileName": "car.json",
            "ledRpm": [{"1": {"redline": 7000, "step": 100, "direction": "sideways"}}],
        }],
    )

    with pytest.raises(ProfileBuildError, match="unsupported RPM generator direction"):
        build_profiles(source.parent, output)


def test_compatibility_metadata_is_not_emitted_to_runtime_profiles(tmp_path):
    source = tmp_path / "src_data" / "lmu"
    output = tmp_path / "data"
    source.mkdir(parents=True)
    template = {
        "_schemaVersion": "vHH3.0",
        "carClass": "TEST",
        "ledNumber": 1,
        "redlineBlinkInterval": 0,
        "ledColor": ["#FFFF0000", "#FF00FF00"],
        "ledRpm": [{"1": [7000, 6000]}],
        "_downgradeOverrides": {"v2.0.0": {"ledColor": ["#00000000", "#FF00FF00"]}},
        "variants": [{
            "carName": "Car",
            "carId": "car",
            "fileName": "car.json",
            "_downgradeOverrides": {"v2.0.0": {"carClass": "LEGACY"}},
        }],
    }
    (source / "car.jsonc").write_text(json.dumps(template), encoding="utf-8")

    build_profiles(source.parent, output)

    generated = json.loads((output / "lmu" / "car.json").read_text(encoding="utf-8"))
    assert "_downgradeOverrides" not in generated
