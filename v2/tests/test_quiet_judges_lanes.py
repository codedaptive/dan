# codechi:test rit
"""Patrol lead counts and lines from the lane's helper transcripts."""
from types import SimpleNamespace

import pytest
from dan.model.patrol import LaneStates
from dan.patrol.lane_lines import lane_lines
from dan.patrol.lead_state import open_work_order_leads
from dan.testing.patrol_records import quiet_judge_transcript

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
def test_open_work_order_leads(patrol_inputs, tmp_path, monkeypatch, state, inside, activity, expected, resumed):
    ports = patrol_inputs(tmp_path)
    tree = tmp_path / "repair"
    ports.files.ensure_folder(tree)
    rec = quiet_judge_transcript(ports.files, tmp_path)(tree, state, resumed=resumed)
    if inside:
        ports.ledger.occupied.add(tree)
    ports.ledger.activity[tree] = activity
    records = [{"wo": "repair", "zone": "alpha", "tree": str(tree)}]
    assert open_work_order_leads(ports, object(), "alpha", records, set(), NOW, rec) == expected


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
    ("quiet", "working", "stage-lead", [
        "alpha: QUIET LEAD on repair: helper lead42 last wrote at 12:00 (prompt)",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("missing", "working", "stage-listed", [
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("missing", "working", "gone-listed", [
        "alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("missing", "working", "stage-unlisted", [
        "alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued",
        'alpha: 1 ledger row(s) past queued with no live lead for a day or more; close or requeue them (a row that waits on purpose: stage it "waits for <what>"; a running lead\'s row names its tree)']),
    ("quiet", "working", "stage-unlisted", [
        "alpha: QUIET LEAD on repair: helper lead42 last wrote at 12:00 (prompt)",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued"]),
    ("dead", "working", "stage-unlisted", [
        "alpha: DEAD LEAD on repair: helper lead42 (repair) last wrote at 12:00 (interrupt)",
        "alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued",
        'alpha: 1 ledger row(s) past queued with no live lead for a day or more; close or requeue them (a row that waits on purpose: stage it "waits for <what>"; a running lead\'s row names its tree)']),
    ("handed back", "working", "stage-unlisted", [
        "alpha: HANDED BACK LEAD on repair: helper lead42 (repair) handed back, last wrote at 12:00",
        "alpha: SERIAL, 0 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued",
        'alpha: 1 ledger row(s) past queued with no live lead for a day or more; close or requeue them (a row that waits on purpose: stage it "waits for <what>"; a running lead\'s row names its tree)']),
], ids=["blocked-serial", "retry-serial", "quiet-serial", "dead-serial", "handback-serial",
        "blocked-idle", "retry-idle", "quiet-idle", "dead-idle", "handback-idle", "open-retry-serial",
        "unlisted-blocked", "unlisted-retry", "unlisted-quiet", "landing-wait-skipped",
        "landing-wait-open", "nonlanding-wait-open", "agent-id-gone-folder", "stage-lead-brief",
        "stage-listed-missing", "gone-tree-listed-missing", "stage-unlisted-missing", "stage-unlisted-quiet", "stage-unlisted-dead", "stage-unlisted-handback"])
def test_lane_lines(patrol_inputs, tmp_path, monkeypatch, shape, state, status, source, expected):
    ports = patrol_inputs(tmp_path)
    tree = tmp_path / "repair"
    ports.files.ensure_folder(tree)
    rec = ({} if state == "missing" else quiet_judge_transcript(ports.files, tmp_path)(
        tree, state, brief=source in ("stage-lead", "stage-unlisted")))
    monkeypatch.setattr("dan.patrol.lane_lines.stamp", lambda epoch, style: "12:00")
    rows = [["q1", "queued", "-"], ["q2", "queued", "-"]]
    active, dead, records = [], [], []
    if source in ("ledger", "agent-id", "stage-lead"):
        rows.insert(0, ["repair", "lead lead42 (12-26)" if source == "stage-lead" else "building",
                        "agent-lead42" if source == "agent-id" else "tree-id"])
        if shape == "today" or state == "dead":
            dead = ["repair"]
        else:
            active = ["repair"]
    elif source in ("stage-listed", "stage-unlisted"):
        rows.insert(0, ["repair", "lead lead42 (12-26)", "-"])
        if source == "stage-listed":
            active = ["repair"]
    elif source == "gone-listed":
        rows.insert(0, ["repair", "building", "gone-id"])
        dead = ["repair"]
    elif source == "open":
        records = [{"wo": "repair", "zone": "alpha", "tree": str(tree)}]
    elif source in ("wait-open-landing", "wait-open-nonlanding"):
        rows.insert(0, ["repair", "waits for review", "tree-id"])
        records = [{"wo": "repair", "zone": "alpha", "tree": str(tree)}]
        if source == "wait-open-nonlanding":
            active = ["repair"]
    else:
        rows.insert(0, ["repair", "waits for review" if source == "skipped" else "building", "tree-id"])
    parked = int(source in ("unlisted", "stage-unlisted"))
    work = LaneStates(rows, active, dead, parked, ["q1", "q2"], {})
    monkeypatch.setattr(ports.ledger, "lane_states", lambda *args: work)
    ports.ledger.paths["alpha", "tree-id"] = tree
    ports.ledger.activity[tree] = 990_000
    team = SimpleNamespace(root=tmp_path, m={"land": {"enabled": source in ("skipped", "wait-open-landing")}})
    assert lane_lines(ports, team, "alpha", {}, {"alpha": status}, {"alpha": rec}, {}, NOW, 20,
                      records=records) == expected


def test_no_transcript_reads_no_registry(patrol_inputs, tmp_path, monkeypatch):
    ports = patrol_inputs(tmp_path)
    tree = tmp_path / "repair"
    ports.files.ensure_folder(tree)
    ports.ledger.paths["alpha", "agent-lead42"] = tree
    registry_calls = []

    def lane_states(team, lane, record, now, transcript):
        if transcript is None:
            registry_calls.append(lane)
        return LaneStates([["repair", "building", "agent-lead42"], ["q1", "queued", "-"], ["q2", "queued", "-"]],
                ["repair"], [], 0, ["q1", "q2"], {})

    monkeypatch.setattr(ports.ledger, "lane_states", lane_states)
    actual = lane_lines(ports, SimpleNamespace(root=tmp_path), "alpha", {}, {"alpha": "working"}, {"alpha": {}}, {}, NOW, 20)

    assert registry_calls == []
    assert actual == [
        "alpha: LEAD NOT FOUND on repair: no helper of the lane's current session is named by its agent- token or names its folder",
        "alpha: SERIAL, 1 lead running and 2 queued (q1, q2); start a lead now for each of the 2 queued",
    ]
