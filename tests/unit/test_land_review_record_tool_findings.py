# codechi:test zit
"""Contracts for recording cctao's JSON findings."""

import copy
import json
from functools import partial
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock

import dan.landing.findings.tools as subject
import pytest
from dan.landing.checks import record as checks_record
from dan.landing.findings import store as findings_store
from dan.testing.landing_jobs import isolate
from landing_cases import review_ports  # noqa: F401

SECURITY = '{"rule":"secret2_x","kind":"security","severity":"error","path":"app/a.py","line":3,"what":"leak"}'
QUALITY = '{"rule":"style","kind":"quality","severity":"error","path":"cli/b.py","line":8,"what":"bad"}'
WARNING = '{"severity":"warning"}'


@pytest.fixture
def recorder(ports, tmp_path, monkeypatch):
    store = {}
    events = []
    locked = [False]
    team = SimpleNamespace(
        zones={"app": ["app", "a:b.py"], "cli": ["cli", "tao.toml"], "tools": ["tools/rules.toml"]},
        repo=tmp_path,
        manifest="team.toml",
        v55=True,
        m={"assistants": [{"name": "Designer-Dan", "role": "designer"}]},
        notify=Mock(),
        c=lambda key, default: default,
    )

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

    team.notify.side_effect = send
    ports.FindingsLock, ports.load_findings, ports.save_findings = Lock, load, save
    ports.now = lambda: "2026-11-17T10:00:00Z"
    return SimpleNamespace(
        record=partial(subject.record_tool_findings, ports, rules="tao.toml"),
        team=team,
        store=store,
        events=events,
    )


def test_full_record_shape_and_severity_mapping(recorder):
    report = '{"exit":1,"findings":[' + QUALITY + "," + SECURITY + "," + WARNING + "]}"
    assert recorder.record(recorder.team, report, "W1") == ["W1#1", "W1#2"]
    assert recorder.store["W1"] == [
        {
            "id": "W1#1",
            "time": "2026-11-17T10:00:00Z",
            "by": "cctao",
            "also": [],
            "feature": "W1",
            "wos": ["W1"],
            "zone": "cli",
            "where": "cli/b.py:8",
            "line": 8,
            "severity": 2,
            "kind": "quality",
            "what": "Reason: style bad",
            "belongs": None,
            "fixed_by": None,
            "state": "warned",
            "closed": "2026-11-17T10:00:00Z",
            "reason": "a rule finding: it warns and is counted, never refuses",
        },
        {
            "id": "W1#2",
            "time": "2026-11-17T10:00:00Z",
            "by": "cctao",
            "also": [],
            "feature": "W1",
            "wos": ["W1"],
            "zone": "app",
            "where": "app/a.py:3",
            "line": 3,
            "severity": 2,
            "kind": "security",
            "what": "Reason: secret2_x leak",
            "belongs": None,
            "fixed_by": None,
            "state": "open",
            "closed": None,
            "reason": None,
        },
    ]
    assert recorder.events == ["enter", "save", "exit"]
    calls = recorder.team.notify.call_args_list
    assert sorted(call.args[:2] for call in calls) == [("Designer-Dan", "NOTE"), ("orc", "NOTE")]
    designer = next(call.args[2] for call in calls if call.args[0] == "Designer-Dan")
    assert designer.startswith("FIX-FORWARD W1#2") and "security" in designer.lower()


def test_severity_requires_exact_error(recorder):
    report = """{"findings":[
        {"rule":"style","kind":"quality","severity":"error","path":"cli/b.py","line":8,"what":"bad"},
        {"rule":"style","kind":"quality","severity":"Error","path":"cli/b.py","line":8,"what":"upper"},
        {"rule":"style","kind":"quality","severity":"errors","path":"cli/b.py","line":8,"what":"plural"},
        {"severity":"warning"}
    ]}"""
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert [row["severity"] for row in recorder.store["W1"]] == [2]
    recorder.team.notify.assert_not_called()


def test_v54_security_routes_to_land(recorder):
    recorder.team.v55 = False
    assert recorder.record(recorder.team, '{"exit":4,"findings":[' + SECURITY + "]}", "W1") == ["W1#1"]
    row = recorder.store["W1"][0]
    assert row["state"] == "open"
    calls = recorder.team.notify.call_args_list
    assert sorted(call.args[:2] for call in calls) == [("Designer-Dan", "NOTE"), ("orc", "NOTE")]
    assert next(call.args[2] for call in calls if call.args[0] == "Designer-Dan").startswith("FIX-FORWARD W1#1")


@pytest.mark.parametrize("line", [3, 9], ids=["same-line", "different-line"])
def test_existing_finding_dedupes_without_save(recorder, line):
    recorder.store["W1"] = [{"by": "cctao", "what": "Reason: secret2_x leak", "where": "app/a.py:3"}]
    report = '{"findings":[' + SECURITY.replace('"line":3', f'"line":{line}') + "]}"
    assert recorder.record(recorder.team, report, "W1") == []
    assert "save" not in recorder.events
    recorder.team.notify.assert_not_called()


def test_legacy_row_strips_only_its_last_line(recorder):
    recorder.store["W1"] = [{"by": "cctao", "what": "Reason: secret2_x leak", "where": "a:3:5"}]
    report = '{"findings":[' + SECURITY.replace("app/a.py", "a:3").replace('"line":3', '"line":9') + "]}"
    assert recorder.record(recorder.team, report, "W1") == []
    report = '{"findings":[' + SECURITY.replace("app/a.py", "a") + "]}"
    assert recorder.record(recorder.team, report, "W1") == ["W1#2"]


def test_non_cctao_does_not_dedupe(recorder):
    recorder.store["W1"] = [{"by": "Kong", "what": "Reason: secret2_x leak", "where": "app/a.py:3"}]
    assert recorder.record(recorder.team, '{"findings":[' + SECURITY + "]}", "W1") == ["W1#2"]
    assert len(recorder.store["W1"]) == 2
    assert recorder.team.notify.call_count == 2


def test_dedupe_distinguishes_message_and_path(recorder):
    report = (
        '{"findings":['
        + SECURITY
        + ","
        + SECURITY.replace('"what":"leak"', '"what":"other"')
        + ","
        + SECURITY.replace("app/a.py", "cli/b.py")
        + "]}"
    )
    assert recorder.record(recorder.team, report, "W1") == ["W1#1", "W1#2", "W1#3"]
    assert [row["where"] for row in recorder.store["W1"]] == ["app/a.py:3", "app/a.py:3", "cli/b.py:3"]
    assert recorder.team.notify.call_count == 6


def test_colon_in_path_dedupes_by_last_colon(recorder):
    report = (
        '{"findings":['
        + SECURITY.replace("app/a.py", "a:b.py")
        + ","
        + SECURITY.replace("app/a.py", "a:b.py").replace('"line":3', '"line":4')
        + "]}"
    )
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert recorder.store["W1"][0]["where"] == "a:b.py:3"
    assert recorder.team.notify.call_count == 2


def test_ids_count_existing_rows_and_return_report_order(recorder):
    recorder.store["W1"] = [{"by": "Kong"}, {"by": "Kong"}]
    assert recorder.record(recorder.team, '{"findings":[' + SECURITY + "," + QUALITY + "]}", "W1") == ["W1#3", "W1#4"]
    assert [(row["id"], row["kind"]) for row in recorder.store["W1"][2:]] == [("W1#3", "security"), ("W1#4", "quality")]


@pytest.mark.parametrize(
    "kind, zones, lanes, path, expected",
    [
        pytest.param("finding", {"app": ["app"], "cli": ["cli"]}, {}, "other.py", "orc", id="unowned"),
        pytest.param(
            "finding",
            {"data": ["."], "training": ["."], "testing": ["."]},
            {"data": ["test_data_a"], "training": ["test_train_b"], "testing": ["test_test_c"]},
            "tests/test_train_b.py",
            "orc",
            id="tie-finding-orc",
        ),
        pytest.param("rule", {"data": ["."], "training": ["."]}, {}, "tao.toml", "orc", id="dot-rule-unmapped"),
    ],
)
def test_finding_zone_is_owner_else_orchestrator(recorder, kind, zones, lanes, path, expected):
    recorder.team.zones = zones
    recorder.team.repo = MagicMock()
    recorder.team.repo.__truediv__.return_value.read_text.return_value = json.dumps({"lanes": lanes})
    recorder.team.c = lambda key, default: "owners.json" if key == "test_owners" else default
    report = (
        json.dumps({"findings": [dict(json.loads(QUALITY), path=path)]})
        if kind == "finding"
        else json.dumps({"findings": [], "covers_nothing": [{"rule": "own-x"}]})
    )
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert recorder.store["W1"][0]["zone"] == expected


@pytest.mark.parametrize(
    "report",
    [
        "not json",
        "[]",
        '{"findings":{}}',
        '{"findings":[' + SECURITY + ',"stray"]}',
        '{"findings":['
        + QUALITY
        + ',{"kind":"security","severity":"error","path":"app/a.py","line":3,"what":"leak"}]}',
        '{"findings":[{"rule":"r","severity":"error","path":"a","line":1,"what":"x"}]}',
        '{"findings":[{"rule":"r","kind":"security","severity":"error","line":1,"what":"x"}]}',
        '{"findings":[{"rule":"r","kind":"security","severity":"error","path":"a","line":1}]}',
        '{"findings":[{"rule":"r","kind":"security","severity":"error","path":"a","what":"x"}]}',
        '{"findings":[' + SECURITY.replace('"line":3', '"line":"3"') + "]}",
        '{"findings":[' + SECURITY.replace('"line":3', '"line":true') + "]}",
    ],
)
def test_invalid_report_is_atomic(recorder, report):
    recorder.store["W1"] = [{"by": "Kong", "what": "existing", "where": "x:1"}]
    with pytest.raises(ValueError):
        recorder.record(recorder.team, report, "W1")
    assert recorder.store == {"W1": [{"by": "Kong", "what": "existing", "where": "x:1"}]}
    assert "save" not in recorder.events
    recorder.team.notify.assert_not_called()


def test_null_line_security_records_path_and_routes(recorder):
    report = '{"findings":[' + SECURITY.replace('"line":3', '"line":null') + "]}"
    try:
        ids = recorder.record(recorder.team, report, "W1")
    except ValueError as exc:
        pytest.fail(f"null line must be accepted: {exc}")
    assert ids == ["W1#1"]
    assert recorder.store["W1"] == [
        {
            "id": "W1#1",
            "time": "2026-11-17T10:00:00Z",
            "by": "cctao",
            "also": [],
            "feature": "W1",
            "wos": ["W1"],
            "zone": "app",
            "where": "app/a.py",
            "line": None,
            "severity": 2,
            "kind": "security",
            "what": "Reason: secret2_x leak",
            "belongs": None,
            "fixed_by": None,
            "state": "open",
            "closed": None,
            "reason": None,
        },
    ]
    calls = recorder.team.notify.call_args_list
    assert sorted(call.args[:2] for call in calls) == [("Designer-Dan", "NOTE"), ("orc", "NOTE")]
    assert next(call.args[2] for call in calls if call.args[0] == "Designer-Dan").startswith("FIX-FORWARD W1#1")


@pytest.mark.parametrize(
    "findings,where",
    [
        (SECURITY.replace('"line":3', '"line":null') + "," + SECURITY, "app/a.py"),
        (SECURITY + "," + SECURITY.replace('"line":3', '"line":null'), "app/a.py:3"),
    ],
)
def test_null_and_lined_findings_dedupe_in_either_order(recorder, findings, where):
    try:
        ids = recorder.record(recorder.team, '{"findings":[' + findings + "]}", "W1")
    except ValueError as exc:
        pytest.fail(f"null line must be accepted: {exc}")
    assert ids == ["W1#1"]
    assert [row["where"] for row in recorder.store["W1"]] == [where]
    assert recorder.team.notify.call_count == 2


@pytest.mark.parametrize(
    "findings,lines",
    [
        (
            SECURITY.replace("app/a.py", "a:3").replace('"line":3', '"line":null')
            + ","
            + SECURITY.replace("app/a.py", "a"),
            [None, 3],
        ),
        (
            SECURITY.replace("app/a.py", "a")
            + ","
            + SECURITY.replace("app/a.py", "a:3").replace('"line":3', '"line":null'),
            [3, None],
        ),
    ],
    ids=["null-first", "lined-first"],
)
def test_numeric_suffix_path_is_distinct_from_line(recorder, findings, lines):
    assert recorder.record(recorder.team, '{"findings":[' + findings + "]}", "W1") == ["W1#1", "W1#2"]
    assert [(row["id"], row["where"], row["line"]) for row in recorder.store["W1"]] == [
        ("W1#1", "a:3", lines[0]),
        ("W1#2", "a:3", lines[1]),
    ]
    assert recorder.team.notify.call_count == 4


@pytest.mark.parametrize(
    "stored", [{"where": "a:b.py", "line": None}, {"where": "a:b.py"}], ids=["null-line", "no-line-key"]
)
def test_colon_without_numeric_suffix_is_not_a_line(recorder, stored):
    recorder.store["W1"] = [{"by": "cctao", "what": "Reason: secret2_x leak", **stored}]
    report = '{"findings":[' + SECURITY.replace("app/a.py", "a") + "]}"
    assert recorder.record(recorder.team, report, "W1") == ["W1#2"]
    assert recorder.store["W1"][1]["where"] == "a:3"
    assert recorder.team.notify.call_count == 2


def test_covers_nothing_with_warning_records_rule_file_row(recorder):
    report = '{"exit":6,"findings":[' + WARNING + '],"covers_nothing":[{"rule":"own-x"}]}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert recorder.store["W1"] == [
        {
            "id": "W1#1",
            "time": "2026-11-17T10:00:00Z",
            "by": "cctao",
            "also": [],
            "feature": "W1",
            "wos": [],
            "zone": "cli",
            "where": "tao.toml",
            "line": None,
            "severity": 2,
            "kind": "rule-file",
            "what": "Reason: own-x covers nothing",
            "belongs": None,
            "fixed_by": None,
            "state": "open",
            "closed": None,
            "reason": None,
        },
    ]
    assert recorder.events == ["enter", "save", "exit"]
    recorder.team.notify.assert_not_called()


def test_covers_nothing_follows_error_findings_in_list_order(recorder):
    report = (
        '{"exit":6,"findings":[' + QUALITY + "," + SECURITY + '],"covers_nothing":[{"rule":"own-x"},{"rule":"own-y"}]}'
    )
    assert recorder.record(recorder.team, report, "W1") == ["W1#1", "W1#2", "W1#3", "W1#4"]
    assert [(row["id"], row["what"]) for row in recorder.store["W1"]] == [
        ("W1#1", "Reason: style bad"),
        ("W1#2", "Reason: secret2_x leak"),
        ("W1#3", "Reason: own-x covers nothing"),
        ("W1#4", "Reason: own-y covers nothing"),
    ]
    assert [row["zone"] for row in recorder.store["W1"][2:]] == ["cli", "cli"]
    assert recorder.team.notify.call_count == 2


def test_covers_nothing_unowned_rule_file_falls_back_to_orc(recorder):
    recorder.team.zones["cli"].remove("tao.toml")
    report = '{"exit":6,"findings":[],"covers_nothing":[{"rule":"own-x","engine":"ruff"}]}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert recorder.store["W1"][0]["zone"] == "orc"
    assert recorder.store["W1"][0]["where"] == "tao.toml"


def test_covers_nothing_duplicate_rules_in_one_report_record_once(recorder):
    report = (
        '{"exit":6,"findings":[],"covers_nothing":[{"rule":"own-x","engine":"ruff"},{"rule":"own-x","engine":"ruff"}]}'
    )
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert [(row["id"], row["kind"], row["where"], row["zone"], row["what"]) for row in recorder.store["W1"]] == [
        ("W1#1", "rule-file", "tao.toml", "cli", "Reason: own-x covers nothing"),
    ]
    recorder.team.notify.assert_not_called()


@pytest.mark.parametrize(
    "rules,zone",
    [
        pytest.param("tao.toml", "cli", id="root-rule-file"),
        pytest.param("tools/rules.toml", "tools", id="nested-rule-file"),
    ],
)
def test_covers_nothing_second_call_does_not_save(recorder, rules, zone):
    report = '{"exit":6,"findings":[],"covers_nothing":[{"rule":"own-x"}]}'
    assert recorder.record(recorder.team, report, "W1", rules=rules) == ["W1#1"]
    assert recorder.record(recorder.team, report, "W1", rules=rules) == []
    assert recorder.events == ["enter", "save", "exit", "enter", "exit"]
    assert len(recorder.store["W1"]) == 1
    row = recorder.store["W1"][0]
    assert (row["where"], row["zone"], row["what"]) == (rules, zone, "Reason: own-x covers nothing")
    recorder.team.notify.assert_not_called()


def test_null_covers_nothing_records_only_the_findings(recorder):
    report = '{"exit":4,"findings":[' + SECURITY + '],"covers_nothing":null}'
    assert recorder.record(recorder.team, report, "W1") == ["W1#1"]
    assert [row["where"] for row in recorder.store["W1"]] == ["app/a.py:3"]
    assert recorder.team.notify.call_count == 2


@pytest.mark.parametrize("covers", [{}, False, "own-x", ["own-x"], [{"rule": 1}], [{}]])
def test_invalid_covers_nothing_is_atomic_before_lock(recorder, covers):
    recorder.store["W1"] = [{"by": "Kong", "what": "existing", "where": "x:1"}]
    report = json.dumps({"findings": [json.loads(SECURITY)], "covers_nothing": covers})
    with pytest.raises(ValueError):
        recorder.record(recorder.team, report, "W1")
    assert recorder.store == {"W1": [{"by": "Kong", "what": "existing", "where": "x:1"}]}
    assert recorder.events == []
    recorder.team.notify.assert_not_called()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, checks_record, 'git', 'now')
    isolate(monkeypatch, findings_store, 'FindingsLock', 'agree_finding', 'finding_receipt', 'load_findings', 'now', 'require_v55', 'save_findings')
    isolate(monkeypatch, subject, 'now')
