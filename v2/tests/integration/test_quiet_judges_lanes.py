"""Patrol lead counts and lines from the lane's helper transcripts."""
import time

import pytest

from conftest import integration_module
from codeteam2.lane_lines import lane_lines
from codeteam2.open_work_order_leads import open_work_order_leads
from codeteam2.program import v1

pytestmark = integration_module
NOW = 1_000_000.0


@pytest.mark.parametrize("state,inside,activity,expected,resumed", [
    pytest.param("retry wait", False, 990_000, ["repair"], False, id="retry-quiet-tree"),
    pytest.param("blocked", False, 990_000, ["repair"], False, id="blocked-quiet-tree"),
    pytest.param("quiet", False, 990_000, ["repair"], False, id="quiet-quiet-tree"),
    pytest.param("handed back", False, 990_000, [], False, id="handback-not-counted"),
    pytest.param("dead", True, 990_000, [], False, id="dead-not-counted-occupied-tree"),
    pytest.param("dead", False, 999_900, [], False, id="dead-recent-tree"),
    pytest.param("retry wait", False, 990_000, ["repair"], True, id="rework-retry-quiet-tree"),
    pytest.param("blocked", False, 990_000, ["repair"], True, id="rework-blocked-quiet-tree"),
    pytest.param("quiet", False, 990_000, ["repair"], True, id="rework-quiet-quiet-tree"),
    pytest.param("dead", True, 990_000, [], True, id="rework-dead-occupied-tree"),
    pytest.param("dead", False, 999_900, [], True, id="rework-dead-recent-tree"),
    pytest.param("handed back", False, 999_900, [], True, id="rework-handback-recent-tree"),
])
def test_open_work_order_leads(tmp_path, monkeypatch, quiet_judge_transcript, state, inside, activity, expected, resumed):
    tree = tmp_path / "repair"
    tree.mkdir()
    rec = quiet_judge_transcript(tree, state, resumed=resumed)
    monkeypatch.setattr(v1, "_landing_holds", lambda *_: False)
    monkeypatch.setattr(v1, "_someone_inside", lambda *_: inside)
    monkeypatch.setattr(v1, "_last_activity", lambda *_: activity)
    monkeypatch.setattr(v1, "PATROL_DEAD_MIN", 60)
    records = [{"wo": "repair", "zone": "alpha", "tree": str(tree)}]
    assert open_work_order_leads(object(), "alpha", records, set(), NOW, rec) == expected


@pytest.mark.parametrize("shape", ["today", "narrowed"])
@pytest.mark.parametrize("state,status,source,expected", [
    ("blocked", "working", "ledger", [
        "alpha: BLOCKED LEAD on repair: waits on command build since 12:00",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("retry wait", "working", "ledger", [
        "alpha: LEAD IN RETRY WAIT on repair: helper lead42 waits out an API retry since 12:00",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("quiet", "working", "ledger", [
        "alpha: QUIET LEAD on repair: helper lead42 last wrote at 12:00 (prompt)",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("dead", "working", "ledger", [
        "alpha: DEAD LEAD on repair: helper lead42 (repair) last wrote at 12:00 (interrupt)",
        "alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("handed back", "working", "ledger", [
        "alpha: HANDED BACK LEAD on repair: helper lead42 (repair) handed back, last wrote at 12:00",
        "alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("blocked", "idle", "ledger", ["alpha: BLOCKED LEAD on repair: waits on command build since 12:00"]),
    ("retry wait", "idle", "ledger", [
        "alpha: LEAD IN RETRY WAIT on repair: helper lead42 waits out an API retry since 12:00"]),
    ("quiet", "idle", "ledger", ["alpha: QUIET LEAD on repair: helper lead42 last wrote at 12:00 (prompt)"]),
    ("dead", "idle", "ledger", [
        "alpha: IDLE WITH WORK, idle 30 min, 2 queued (q1, q2)",
        "alpha: DEAD LEAD on repair: helper lead42 (repair) last wrote at 12:00 (interrupt)"]),
    ("handed back", "idle", "ledger", [
        "alpha: IDLE WITH WORK, idle 30 min, 2 queued (q1, q2)",
        "alpha: HANDED BACK LEAD on repair: helper lead42 (repair) handed back, last wrote at 12:00"]),
    ("retry wait", "working", "open", ["alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("blocked", "working", "unlisted", [
        "alpha: BLOCKED LEAD on repair: waits on command build since 12:00",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("retry wait", "working", "unlisted", [
        "alpha: LEAD IN RETRY WAIT on repair: helper lead42 waits out an API retry since 12:00",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("quiet", "working", "unlisted", [
        "alpha: QUIET LEAD on repair: helper lead42 last wrote at 12:00 (prompt)",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("dead", "working", "skipped", ["alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("blocked", "working", "wait-open-landing", ["alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("blocked", "working", "wait-open-nonlanding", ["alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("quiet", "working", "agent-id", [
        "alpha: QUIET LEAD on repair: helper lead42 last wrote at 12:00 (prompt)",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
], ids=["blocked-serial", "retry-serial", "quiet-serial", "dead-serial", "handback-serial",
        "blocked-idle", "retry-idle", "quiet-idle", "dead-idle", "handback-idle", "open-retry-serial",
        "unlisted-blocked", "unlisted-retry", "unlisted-quiet", "landing-wait-skipped",
        "landing-wait-open", "nonlanding-wait-open", "agent-id-gone-folder"])
def test_lane_lines(tmp_path, monkeypatch, quiet_judge_transcript, shape, state, status, source, expected):
    tree = tmp_path / "repair"
    tree.mkdir()
    rec = quiet_judge_transcript(tree, state)
    monkeypatch.setattr(time, "localtime", lambda _: time.struct_time((1970, 1, 1, 12, 0, 0, 3, 1, -1)))
    rows = [["q1", "queued", "-"], ["q2", "queued", "-"]]
    active, dead, records = [], [], []
    if source in ("ledger", "agent-id"):
        rows.insert(0, ["repair", "building", "agent-lead42" if source == "agent-id" else "tree-id"])
        if shape == "today" or state == "dead":
            dead = ["repair"]
        else:
            active = ["repair"]
    elif source == "open":
        records = [{"wo": "repair", "zone": "alpha", "tree": str(tree)}]
    elif source in ("wait-open-landing", "wait-open-nonlanding"):
        rows.insert(0, ["repair", "waits for review", "tree-id"])
        records = [{"wo": "repair", "zone": "alpha", "tree": str(tree)}]
        if source == "wait-open-nonlanding":
            active = ["repair"]
    else:
        rows.insert(0, ["repair", "waits for review" if source == "skipped" else "building", "tree-id"])
    parked = int(source == "unlisted")
    monkeypatch.setattr(v1, "lane_states", lambda *_: (rows, active, dead, parked, ["q1", "q2"], {}))
    monkeypatch.setattr(v1, "awaited", lambda *_: set())
    monkeypatch.setattr(v1, "landing", lambda *_: source in ("skipped", "wait-open-landing"))
    monkeypatch.setattr(v1, "_lead_paths", lambda _t, _n, ids: [tree] if ids and source != "agent-id" else [])
    monkeypatch.setattr(v1, "_landing_holds", lambda *_: False)
    monkeypatch.setattr(v1, "_someone_inside", lambda *_: False)
    monkeypatch.setattr(v1, "_last_activity", lambda *_: 990_000)
    monkeypatch.setattr(v1, "PATROL_DEAD_MIN", 60)
    assert lane_lines(object(), "alpha", {}, {"alpha": status}, {"alpha": rec}, {}, NOW, 20,
                      records=records) == expected


def test_no_transcript_reads_no_registry(tmp_path, monkeypatch):
    tree = tmp_path / "repair"
    tree.mkdir()
    (tmp_path / ".ledger.md").write_text(
        "repair · building · agent-lead42\nq1 · queued · -\nq2 · queued · -\n")
    registry_calls = []

    def registry_file(*args):
        registry_calls.append(("registry_file", args))
        return tmp_path / "registry.json"

    def load_json(*args):
        registry_calls.append(("load_json", args))
        return {}

    monkeypatch.setattr(v1, "lane_ledger_dir", lambda *_: tmp_path)
    monkeypatch.setattr(v1, "registry_file", registry_file)
    monkeypatch.setattr(v1, "load_json", load_json)
    monkeypatch.setattr(v1, "awaited", lambda *_: set())
    monkeypatch.setattr(v1, "landing", lambda *_: False)
    monkeypatch.setattr(v1, "_lead_paths", lambda _t, _n, ids: [tree] if ids else [])
    actual = lane_lines(object(), "alpha", {}, {"alpha": "working"}, {"alpha": {}}, {}, NOW, 20)

    assert registry_calls == []
    assert actual == [
        "alpha: LEAD NOT FOUND on repair: no helper of the lane's current session is named by its agent- token or names its folder",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued",
    ]
