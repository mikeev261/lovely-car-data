from reconcile_upstream import build_overrides


def test_build_overrides_records_only_semantic_differences(tmp_path):
    reference = tmp_path / "reference"
    generated = tmp_path / "generated"
    (reference / "lmu").mkdir(parents=True)
    (generated / "lmu").mkdir(parents=True)
    (reference / "lmu" / "car.json").write_text(
        '{"carId":"car","ledColor":["official"]}', encoding="utf-8"
    )
    (generated / "lmu" / "car.json").write_text(
        '{"carId":"car","ledColor":["custom"],"statusLeds":[]}', encoding="utf-8"
    )

    result = build_overrides(reference, generated)

    assert result["profiles"]["lmu/car.json"] == {
        "set": {"ledColor": ["official"]},
        "remove": ["statusLeds"],
    }
