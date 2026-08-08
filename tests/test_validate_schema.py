import json

from validate_schema import load_json, validate_profile


def legacy_profile():
    return {
        "_schemaVersion": "v2.0.0",
        "carName": "Test Car",
        "carId": "test-car",
        "carClass": "TEST",
        "ledNumber": 2,
        "redlineBlinkInterval": 100,
        "ledColor": ["#FFFF0000", "#FF00FF00", "#FFFFFF00"],
        "ledRpm": [{"N": [7000, 6000, 6500], "1": [7000, 6000, 6500]}],
    }


def test_valid_legacy_profile():
    assert validate_profile(legacy_profile(), "v2.0.0") == []


def test_legacy_rejects_custom_schema_leakage():
    profile = legacy_profile()
    profile["statusLeds"] = []
    profile["redlineBlinkInterval"] = [0, 100]
    profile["ledRpm"][0]["1"][1] = "6000-6400"

    errors = validate_profile(profile, "v2.0.0")

    assert any("custom keys" in error for error in errors)
    assert any("non-negative integer" in error for error in errors)
    assert any("supported RPM" in error for error in errors)


def test_valid_extended_profile_with_alias_range_and_status_led():
    profile = legacy_profile()
    profile["_schemaVersion"] = "vHH3.0"
    profile["redlineBlinkInterval"] = [0, 100]
    profile["redline1"] = ["#FFFF0000", "#FFFF0000"]
    profile["ledColor"] = ["#FFFF0000", "redline1", "#FF00FF00", "#FFFFFF00"]
    profile["ledRpm"] = [{"1": [6800, 7000, "6000-6400", 6500]}]
    profile["statusLeds"] = [{"event": "abs", "leds": [0], "color": "#FFFFFF00", "blink": False}]

    assert validate_profile(profile, "vHH3.0") == []


def test_duplicate_keys_are_rejected(tmp_path):
    path = tmp_path / "duplicate.json"
    path.write_text('{"carId":"one","carId":"two"}', encoding="utf-8")

    try:
        load_json(path)
    except ValueError as error:
        assert "duplicate key" in str(error)
    else:
        raise AssertionError("duplicate JSON key was accepted")
