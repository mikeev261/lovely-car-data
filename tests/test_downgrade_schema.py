import json

from downgrade_schema import load_template_compatibility_overrides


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
