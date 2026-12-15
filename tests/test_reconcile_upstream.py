from reconcile_upstream import find_differences


def test_find_differences_records_only_semantic_differences(tmp_path):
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

    result = find_differences(reference, generated)

    assert result["lmu/car.json"] == {
        "set": {"ledColor": ["official"]},
        "remove": ["statusLeds"],
    }


def test_find_differences_reports_missing_and_unexpected_profiles(tmp_path):
    reference = tmp_path / "reference"
    generated = tmp_path / "generated"
    (reference / "lmu").mkdir(parents=True)
    (generated / "lmu").mkdir(parents=True)
    (reference / "lmu" / "missing.json").write_text("{}", encoding="utf-8")
    (generated / "lmu" / "unexpected.json").write_text("{}", encoding="utf-8")

    result = find_differences(reference, generated)

    assert result == {
        "lmu/missing.json": {"status": "missing generated profile"},
        "lmu/unexpected.json": {"status": "unexpected generated profile"},
    }
