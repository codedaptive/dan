import json

from dan.landing.records.append_shadow_rows import append_shadow_rows


def test_append_shadow_rows(landing_case):
    ports, team = landing_case
    path = team.root / "results" / "policy-shadow.jsonl"
    ports.files.ensure_folder(path.parent)
    ports.files.write_text(path, '{"kind": "previous"}\n')

    append_shadow_rows(ports, team, [{"kind": "record", "order": "alpha"}, {"kind": "run", "agreed": False}])

    text = ports.files.read_text(path)
    assert text.endswith("\n")
    assert [json.loads(line) for line in text.splitlines()] == [
        {"kind": "previous"},
        {"kind": "record", "order": "alpha", "at": "1970-01-01T00:01:40Z"},
        {"kind": "run", "agreed": False, "at": "1970-01-01T00:01:40Z"},
    ]
