"""Contracts for recording tm's JSON findings."""
import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
SECURITY = '{"rule":"secret2_x","kind":"security","severity":"error","path":"app/a.py","line":3,"what":"leak"}'
QUALITY = '{"rule":"style","kind":"quality","severity":"error","path":"cli/b.py","line":8,"what":"bad"}'
WARNING = '{"severity":"warning"}'


@pytest.fixture
def recorder():
    store = {}
    events = []
    locked = [False]
    team = SimpleNamespace(zones={"app": ["app"], "cli": ["cli"]}, manifest="team.toml", v55=True)

    class Lock:
        def __init__(self, actual_team):
            assert actual_team is team

        def __enter__(self):
            assert not locked[0]
            locked[0] = True
            events.append("enter")

        def __exit__(self, *args):
            assert locked[0]
            locked[0] = False
            events.append("exit")

    def load(actual_team, wo):
        assert actual_team is team and locked[0]
        return copy.deepcopy(store.get(wo, []))

    def save(actual_team, wo, items):
        assert actual_team is team and locked[0]
        events.append("save")
        store[wo] = copy.deepcopy(items)

    def send(*args):
        assert not locked[0] and events[-1] == "exit"

    sink = Mock(side_effect=send)
    sentinel = object()
    owners = {"app/a.py": "app", "cli/b.py": "cli", "a:b.py": "app", "temperare.toml": "cli"}
    def zone(zones, path, in_scope):
        assert zones is team.zones and in_scope is sentinel
        return owners.get(path)

    host = SimpleNamespace(FindingsLock=Lock, load_findings=load, save_findings=save,
                           now=lambda: "2026-11-17T10:00:00Z", owning_zone=zone,
                           in_scope=sentinel, json=json, security_fix_forward=sink)
    append_spec = importlib.util.spec_from_file_location("append_findings_unit", ROOT / "bin/land_v55/append_findings.py")
    append_module = importlib.util.module_from_spec(append_spec)
    append_module.host = host
    append_spec.loader.exec_module(append_module)
    host.append_findings = append_module.append_findings
    spec = importlib.util.spec_from_file_location("record_tool_findings_unit", ROOT / "bin/land_v55/record_tool_findings.py")
    module = importlib.util.module_from_spec(spec)
    module.host = host
    spec.loader.exec_module(module)
    return SimpleNamespace(record=module.record_tool_findings, team=team, store=store, events=events, sink=sink, owners=owners)


def test_full_record_shape_and_severity_mapping(recorder):
    report = '{"exit":1,"findings":[' + QUALITY + ',' + SECURITY + ',' + WARNING + ']}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1", "W1#2"]
    assert recorder.store["W1"] == [
        {"id": "W1#1", "time": "2026-11-17T10:00:00Z", "by": "Temperare", "also": [],
         "feature": "W1", "wos": ["W1"], "zone": "cli", "where": "cli/b.py:8", "line": 8, "severity": 2,
         "kind": "quality", "what": "Reason: style bad", "belongs": None, "fixed_by": None,
         "state": "refused", "closed": "2026-11-17T10:00:00Z",
         "reason": "refused by the check slot; sent back to the lead"},
        {"id": "W1#2", "time": "2026-11-17T10:00:00Z", "by": "Temperare", "also": [],
         "feature": "W1", "wos": ["W1"], "zone": "app", "where": "app/a.py:3", "line": 3, "severity": 2,
         "kind": "security", "what": "Reason: secret2_x leak", "belongs": None, "fixed_by": None,
         "state": "open", "closed": None, "reason": None},
    ]
    assert recorder.events == ["enter", "save", "exit"]
    recorder.sink.assert_called_once_with(recorder.team, recorder.store["W1"][1], "work orders W1",
                                          "codeteam-land team.toml squash app --fixes W1#2")


def test_severity_requires_exact_error(recorder):
    report = '''{"findings":[
        {"rule":"style","kind":"quality","severity":"error","path":"cli/b.py","line":8,"what":"bad"},
        {"rule":"style","kind":"quality","severity":"Error","path":"cli/b.py","line":8,"what":"upper"},
        {"rule":"style","kind":"quality","severity":"errors","path":"cli/b.py","line":8,"what":"plural"},
        {"severity":"warning"}
    ]}'''
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert [row["severity"] for row in recorder.store["W1"]] == [2]
    recorder.sink.assert_not_called()


@pytest.mark.parametrize("v55,fix", [
    (True, "codeteam-land team.toml squash app --fixes W1#1"),
    (False, "codeteam-land team.toml land <wo> --fixes W1#1"),
])
def test_security_routes_after_unlock(recorder, v55, fix):
    recorder.team.v55 = v55
    assert recorder.record(recorder.team, '{"exit":4,"findings":[' + SECURITY + ']}', "W1") == ["W1#1"]
    row = recorder.store["W1"][0]
    assert row["state"] == "open"
    recorder.sink.assert_called_once_with(recorder.team, row, "work orders W1", fix)


def test_quality_is_refused_without_notification(recorder):
    assert recorder.record(recorder.team, '{"findings":[' + QUALITY + ']}', "W1") == ["W1#1"]
    assert recorder.store["W1"][0]["state"] == "refused"
    recorder.sink.assert_not_called()


def test_dedupe_same_report_and_existing_temperare_ignores_line(recorder):
    report = '{"findings":[' + SECURITY + ',' + SECURITY.replace('"line":3', '"line":9') + ']}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert len(recorder.store["W1"]) == 1
    assert recorder.record(recorder.team, report, "W1") == []
    assert len(recorder.store["W1"]) == 1
    assert recorder.sink.call_count == 1


def test_duplicate_existing_finding_does_not_save(recorder):
    recorder.store["W1"] = [{"by": "Temperare", "what": "Reason: secret2_x leak", "where": "app/a.py:3"}]
    assert recorder.record(recorder.team, '{"findings":[' + SECURITY + ']}', "W1") == []
    assert "save" not in recorder.events


def test_legacy_row_strips_only_its_last_line(recorder):
    recorder.store["W1"] = [{"by": "Temperare", "what": "Reason: secret2_x leak", "where": "a:3:5"}]
    report = '{"findings":[' + SECURITY.replace('app/a.py', 'a:3').replace('"line":3', '"line":9') + ']}'
    assert recorder.record(recorder.team, report, "W1") == []
    report = '{"findings":[' + SECURITY.replace('app/a.py', 'a') + ']}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#2"]


def test_legacy_lined_finding_dedupes_different_line(recorder):
    recorder.store["W1"] = [{"by": "Temperare", "what": "Reason: secret2_x leak", "where": "app/a.py:3"}]
    report = '{"findings":[' + SECURITY.replace('"line":3', '"line":9') + ']}'
    assert recorder.record(recorder.team, report, "W1") == []
    assert "save" not in recorder.events
    recorder.sink.assert_not_called()


def test_non_temperare_does_not_dedupe(recorder):
    recorder.store["W1"] = [{"by": "Kong", "what": "Reason: secret2_x leak", "where": "app/a.py:3"}]
    assert recorder.record(recorder.team, '{"findings":[' + SECURITY + ']}', "W1") == ["W1#2"]
    assert len(recorder.store["W1"]) == 2
    assert recorder.sink.call_count == 1


def test_dedupe_distinguishes_message_and_path(recorder):
    report = '{"findings":[' + SECURITY + ',' + SECURITY.replace('"what":"leak"', '"what":"other"') + ',' + SECURITY.replace('app/a.py', 'cli/b.py') + ']}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1", "W1#2", "W1#3"]
    assert [row["where"] for row in recorder.store["W1"]] == ["app/a.py:3", "app/a.py:3", "cli/b.py:3"]
    assert recorder.sink.call_count == 3


def test_colon_in_path_dedupes_by_last_colon(recorder):
    report = '{"findings":[' + SECURITY.replace('app/a.py', 'a:b.py') + ',' + SECURITY.replace('app/a.py', 'a:b.py').replace('"line":3', '"line":4') + ']}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert recorder.store["W1"][0]["where"] == "a:b.py:3"
    assert recorder.sink.call_count == 1


def test_ids_count_existing_rows_and_return_report_order(recorder):
    recorder.store["W1"] = [{"by": "Kong"}, {"by": "Kong"}]
    assert recorder.record(recorder.team, '{"findings":[' + SECURITY + ',' + QUALITY + ']}', "W1") == ["W1#3", "W1#4"]
    assert [(row["id"], row["kind"]) for row in recorder.store["W1"][2:]] == [("W1#3", "security"), ("W1#4", "quality")]


def test_unowned_path_falls_back_to_orchestrator(recorder):
    report = '{"findings":[' + QUALITY.replace('cli/b.py', 'other.py') + ']}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert recorder.store["W1"][0]["zone"] == "orc"


@pytest.mark.parametrize("report", [
    'not json', '[]', '{"findings":{}}', '{"findings":[' + SECURITY + ',"stray"]}',
    '{"findings":[' + QUALITY + ',{"kind":"security","severity":"error","path":"app/a.py","line":3,"what":"leak"}]}',
    '{"findings":[{"rule":"r","severity":"error","path":"a","line":1,"what":"x"}]}',
    '{"findings":[{"rule":"r","kind":"security","severity":"error","line":1,"what":"x"}]}',
    '{"findings":[{"rule":"r","kind":"security","severity":"error","path":"a","line":1}]}',
    '{"findings":[{"rule":"r","kind":"security","severity":"error","path":"a","what":"x"}]}',
    '{"findings":[' + SECURITY.replace('"line":3', '"line":"3"') + ']}',
    '{"findings":[' + SECURITY.replace('"line":3', '"line":true') + ']}',
])
def test_invalid_report_is_atomic(recorder, report):
    recorder.store["W1"] = [{"by": "Kong", "what": "existing", "where": "x:1"}]
    with pytest.raises(ValueError):
        recorder.record(recorder.team, report, "W1")
    assert recorder.store == {"W1": [{"by": "Kong", "what": "existing", "where": "x:1"}]}
    assert "save" not in recorder.events
    recorder.sink.assert_not_called()


def test_incomplete_warning_is_silently_dropped(recorder):
    assert recorder.record(recorder.team, '{"findings":[' + WARNING + ']}', "W1") == []
    assert recorder.store.get("W1", []) == []
    recorder.sink.assert_not_called()


def test_null_line_security_records_path_and_routes(recorder):
    report = '{"findings":[' + SECURITY.replace('"line":3', '"line":null') + ']}'
    try:
        ids = recorder.record(recorder.team, report, "W1")
    except ValueError as exc:
        pytest.fail(f"null line must be accepted: {exc}")
    assert ids == ["W1#1"]
    assert recorder.store["W1"] == [
        {"id": "W1#1", "time": "2026-11-17T10:00:00Z", "by": "Temperare", "also": [],
         "feature": "W1", "wos": ["W1"], "zone": "app", "where": "app/a.py", "line": None, "severity": 2,
         "kind": "security", "what": "Reason: secret2_x leak", "belongs": None, "fixed_by": None,
         "state": "open", "closed": None, "reason": None},
    ]
    recorder.sink.assert_called_once_with(recorder.team, recorder.store["W1"][0], "work orders W1",
                                          "codeteam-land team.toml squash app --fixes W1#1")


@pytest.mark.parametrize("findings,where", [
    (SECURITY.replace('"line":3', '"line":null') + ',' + SECURITY, "app/a.py"),
    (SECURITY + ',' + SECURITY.replace('"line":3', '"line":null'), "app/a.py:3"),
])
def test_null_and_lined_findings_dedupe_in_either_order(recorder, findings, where):
    try:
        ids = recorder.record(recorder.team, '{"findings":[' + findings + ']}', "W1")
    except ValueError as exc:
        pytest.fail(f"null line must be accepted: {exc}")
    assert ids == ["W1#1"]
    assert [row["where"] for row in recorder.store["W1"]] == [where]
    assert recorder.sink.call_count == 1


@pytest.mark.parametrize("findings,lines", [
    (SECURITY.replace('app/a.py', 'a:3').replace('"line":3', '"line":null') + ','
     + SECURITY.replace('app/a.py', 'a'), [None, 3]),
    (SECURITY.replace('app/a.py', 'a') + ','
     + SECURITY.replace('app/a.py', 'a:3').replace('"line":3', '"line":null'), [3, None]),
], ids=["null-first", "lined-first"])
def test_numeric_suffix_path_is_distinct_from_line(recorder, findings, lines):
    assert recorder.record(recorder.team, '{"findings":[' + findings + ']}', "W1") == ["W1#1", "W1#2"]
    assert [(row["id"], row["where"], row["line"]) for row in recorder.store["W1"]] == [
        ("W1#1", "a:3", lines[0]), ("W1#2", "a:3", lines[1]),
    ]
    assert recorder.sink.call_count == 2


@pytest.mark.parametrize("stored", [{"where": "a:b.py", "line": None}, {"where": "a:b.py"}],
                         ids=["null-line", "no-line-key"])
def test_colon_without_numeric_suffix_is_not_a_line(recorder, stored):
    recorder.store["W1"] = [{"by": "Temperare", "what": "Reason: secret2_x leak", **stored}]
    report = '{"findings":[' + SECURITY.replace('app/a.py', 'a') + ']}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#2"]
    assert recorder.store["W1"][1]["where"] == "a:3"
    assert recorder.sink.call_count == 1


def test_covers_nothing_with_warning_records_rule_file_row(recorder):
    report = '{"exit":6,"findings":[' + WARNING + '],"covers_nothing":[{"rule":"own-x"}]}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert recorder.store["W1"] == [
        {"id": "W1#1", "time": "2026-11-17T10:00:00Z", "by": "Temperare", "also": [],
         "feature": "W1", "wos": [], "zone": "cli", "where": "temperare.toml", "line": None, "severity": 2,
         "kind": "rule-file", "what": "Reason: own-x covers nothing", "belongs": None,
         "fixed_by": None, "state": "open", "closed": None, "reason": None},
    ]
    assert recorder.events == ["enter", "save", "exit"]
    recorder.sink.assert_not_called()


def test_covers_nothing_follows_error_findings_in_list_order(recorder):
    report = ('{"exit":6,"findings":[' + QUALITY + ',' + SECURITY + '],'
              '"covers_nothing":[{"rule":"own-x"},{"rule":"own-y"}]}')
    assert recorder.record(recorder.team, report, "W1") == ["W1#1", "W1#2", "W1#3", "W1#4"]
    assert [(row["id"], row["what"]) for row in recorder.store["W1"]] == [
        ("W1#1", "Reason: style bad"), ("W1#2", "Reason: secret2_x leak"),
        ("W1#3", "Reason: own-x covers nothing"), ("W1#4", "Reason: own-y covers nothing"),
    ]
    assert [row["zone"] for row in recorder.store["W1"][2:]] == ["cli", "cli"]
    assert recorder.sink.call_count == 1


def test_covers_nothing_unowned_rule_file_falls_back_to_orc(recorder):
    recorder.owners.pop("temperare.toml")
    report = '{"exit":6,"findings":[],"covers_nothing":[{"rule":"own-x","engine":"ruff"}]}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert recorder.store["W1"][0]["zone"] == "orc"
    assert recorder.store["W1"][0]["where"] == "temperare.toml"


def test_covers_nothing_duplicate_rules_in_one_report_record_once(recorder):
    report = ('{"exit":6,"findings":[],"covers_nothing":'
              '[{"rule":"own-x","engine":"ruff"},{"rule":"own-x","engine":"ruff"}]}')
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert [(row["id"], row["kind"], row["where"], row["zone"], row["what"])
            for row in recorder.store["W1"]] == [
        ("W1#1", "rule-file", "temperare.toml", "cli", "Reason: own-x covers nothing"),
    ]
    recorder.sink.assert_not_called()


def test_covers_nothing_second_call_does_not_save(recorder):
    report = '{"exit":6,"findings":[],"covers_nothing":[{"rule":"own-x"}]}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert recorder.record(recorder.team, report, "W1") == []
    assert recorder.events == ["enter", "save", "exit", "enter", "exit"]
    assert len(recorder.store["W1"]) == 1
    assert recorder.store["W1"][0]["zone"] == "cli"
    recorder.sink.assert_not_called()


def test_null_covers_nothing_records_only_the_findings(recorder):
    report = '{"exit":4,"findings":[' + SECURITY + '],"covers_nothing":null}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert [row["where"] for row in recorder.store["W1"]] == ["app/a.py:3"]
    assert recorder.sink.call_count == 1


@pytest.mark.parametrize("covers", [{}, False, "own-x", ["own-x"], [{"rule": 1}], [{}]])
def test_invalid_covers_nothing_is_atomic_before_lock(recorder, covers):
    recorder.store["W1"] = [{"by": "Kong", "what": "existing", "where": "x:1"}]
    report = json.dumps({"findings": [json.loads(SECURITY)], "covers_nothing": covers})
    with pytest.raises(ValueError):
        recorder.record(recorder.team, report, "W1")
    assert recorder.store == {"W1": [{"by": "Kong", "what": "existing", "where": "x:1"}]}
    assert recorder.events == []
    recorder.sink.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
