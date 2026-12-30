# codechi:test zut
import json
from copy import deepcopy
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from dan.testing import scheduler as loop
from dan.testing.scheduler_codex import CodexTerminal, IDLE
from loop_support import FakeTeam, make_runtime

from dan.scheduler.plan import plan
from dan.scheduler.ready import ready
from dan.scheduler.recovery_turn import recovery_turn


@pytest.mark.parametrize("status,record,between,expected", [
    pytest.param("idle", {"starting_at": 999_990, "first_turn_seen": True, "recovery_pending": True},
                 set(), [], id="recovery-generic-readiness"),
    pytest.param("done", {"starting_at": 995_000, "first_turn_seen": True, "recovery_pending": True},
                 set(), [], id="recovery-long-elapsed"),
    pytest.param("working", {"starting_at": 995_000, "first_turn_seen": True, "recovery_pending": True},
                 {"a"}, [], id="recovery-between-turns"),
    pytest.param("idle", {"starting_at": 995_000, "first_turn_seen": True, "recovery_pending": False},
                 set(), [("deliver", "a", (1,))], id="recovery-complete"),
])
def test_plan_cold_start_recovery(status, record, between, expected):
    assert plan(
        sessions=[("a", "lane")], status={"a": status}, pending={"a": [(1, 999_995)]},
        st={"a": record}, now=1_000_000, cap=16, swap_idle_min=20,
        blocked_alert_min=2, gather_s=0, between_turns=between,
    ) == expected


@pytest.fixture
def recovery_evidence_setup(tmp_path, monkeypatch):
    from dan.fakes.clock import FakeClock
    from dan.fakes.files import FakeFiles
    from dan.team.team_launch_history import LaunchHistory

    files = FakeFiles(tmp_path, clock=FakeClock(10_000))
    team = FakeTeam(tmp_path, ["a"])
    home = team.ports.seats.launch_target(team.team_json(), "a").session_dir
    files.ensure_folder(home)
    transcript = home / "transcript.jsonl"
    files.write_text(transcript, "bound transcript")
    history = LaunchHistory(files, home)
    row = {"team": "m", "seat": "a", "start_id": "start-a", "conversation_id": "conversation-a",
           "kind": "start", "started_at": "1970-01-01T00:16:40+00:00", "delivery_id": "start-token"}
    history.append(row)
    reads, calls, logs, releases = [], [], [], []
    read_bytes = files.read_bytes

    def read(path, **kwargs):
        if str(path) == str(transcript):
            reads.append(path)
        return read_bytes(path, **kwargs)

    monkeypatch.setattr(files, "read_bytes", read)
    result = SimpleNamespace(status="completed", turn_started_at=datetime.fromtimestamp(1100, timezone.utc),
                             api_error=False)

    def evidence(data, *, delivery_id=None, since=None):
        calls.append((data, delivery_id, since))
        if delivery_id is None:
            return SimpleNamespace(status="none", turn_started_at=None, api_error=False)
        return result

    store = loop.FakeStore()
    monkeypatch.setattr(store, "release", lambda key, reason: releases.append(key) or [])
    rt = SimpleNamespace(team=team, files=files, store=store, log=logs.append, turn_evidence=evidence)
    rec = {"address": "term-a", "started_at": 1000, "starting_at": 1000, "start_id": "start-a",
           "sid": "conversation-a", "delivery_id": "start-token", "recovery_pending": True, "seq": 7}
    return SimpleNamespace(rt=rt, rec=rec, files=files, home=home, transcript=transcript, history=history,
                           row=row, result=result, reads=reads, calls=calls, logs=logs, releases=releases)


@pytest.mark.parametrize("harness,change,evidence,other_cause,completed,read", [
    pytest.param("claude", {}, "completed", False, True, True, id="claude-completed"),
    pytest.param("claude", {}, "completed", True, True, True, id="claude-completed-other-hold"),
    pytest.param("codex", {}, "completed", False, True, True, id="codex-completed-task-error"),
    pytest.param("claude", {"api_error": True}, "completed", False, False, True, id="claude-completed-api-error"),
    pytest.param("codex", {"api_error": True}, "completed", False, False, True, id="codex-completed-api-error"),
    pytest.param("codex", {}, "aborted", False, False, True, id="codex-aborted"),
    pytest.param("claude", {}, "none", False, False, True, id="claude-no-turn"),
    pytest.param("claude", {"intervening": True}, "none", False, False, True, id="unrelated-completed-turn"),
    pytest.param("claude", {"duplicate": True}, "none", False, False, True, id="duplicate-token-markers"),
    pytest.param("claude", {"fast": True}, "completed", False, True, True, id="matching-before-display-time"),
    pytest.param("claude", {"missing_token": True}, "completed", False, False, False, id="legacy-launch-token"),
    pytest.param("claude", {"missing_state_token": True}, "completed", False, False, False, id="missing-state-token"),
    pytest.param("claude", {"wrong_token": True}, "completed", False, False, False, id="mismatched-launch-token"),
    pytest.param("claude", {"start_id": "old"}, "completed", False, False, False, id="claude-old-start"),
    pytest.param("claude", {"session_id": "foreign"}, "completed", False, False, False, id="claude-foreign-session"),
    pytest.param("claude", {"session_id": None}, "completed", False, False, False, id="claude-unbound-session"),
    pytest.param("claude", {"source": "compact"}, "completed", False, False, False, id="claude-wrong-source"),
    pytest.param("claude", {"missing_record": True}, "completed", False, False, False, id="missing-session-record"),
    pytest.param("claude", {"wrong_terminal": True}, "completed", False, False, False, id="unrecorded-terminal"),
    pytest.param("claude", {"unassigned_terminal": True}, "completed", False, False, False, id="unassigned-terminal"),
    pytest.param("codex", {"team": "other"}, "completed", False, False, False, id="codex-foreign-team"),
    pytest.param("codex", {"seat": "other"}, "completed", False, False, False, id="codex-foreign-seat"),
    pytest.param("codex", {"launch_team": "other"}, "completed", False, False, False, id="foreign-launch-team"),
    pytest.param("codex", {"launch_seat": "other"}, "completed", False, False, False, id="foreign-launch-seat"),
    pytest.param("codex", {"thread_id": "other"}, "completed", False, False, False, id="codex-foreign-thread"),
    pytest.param("codex", {"start_id": "old"}, "completed", False, False, False, id="codex-old-start"),
    pytest.param("codex", {"start_id": None}, "completed", False, False, False, id="codex-unbound"),
    pytest.param("codex", {"missing_launch": True}, "completed", False, False, False, id="missing-launch"),
    pytest.param("codex", {"unbound_launch": True}, "completed", False, False, False, id="unbound-launch"),
    pytest.param("codex", {"newer_launch": True}, "completed", False, False, False, id="superseded-launch"),
])
def test_recovery_turn_transcript_evidence(recovery_evidence_setup, harness, change, evidence, other_cause,
                                           completed, read):
    s = recovery_evidence_setup
    s.rec["harness"] = harness
    s.rec["recovery_failed"] = "api_error"
    s.result.status = evidence
    s.result.api_error = change.get("api_error", False)
    if s.result.api_error:
        s.rec["last_completed_turn_started_at"] = 1050
        queued = s.rt.store.add("general", "sender", "NOTE", "a", "a", "queued work")
        queued_before = deepcopy(s.rt.store.get(queued))
    if evidence != "completed":
        s.result.turn_started_at = None
    record = ({"start_id": "start-a", "session_id": "conversation-a", "transcript_path": str(s.transcript),
               "source": "startup"} if harness == "claude" else
              {"harness": "codex", "source": "startup", "start_id": "start-a", "thread_id": "conversation-a",
               "rollout": str(s.transcript)})
    special = {"missing_launch", "unbound_launch", "newer_launch", "missing_record", "wrong_terminal", "unassigned_terminal",
               "launch_team", "launch_seat", "missing_token", "missing_state_token", "wrong_token",
               "intervening", "duplicate", "fast", "api_error"}
    if change.get("intervening"):
        s.files.write_text(s.transcript, "unrelated user turn completed without a delivery token")
    if change.get("duplicate"):
        s.files.write_text(s.transcript, "two user turns carry [delivery start-token]")
    if change.get("fast"):
        s.result.turn_started_at = datetime.fromtimestamp(999, timezone.utc)
    if change.get("missing_state_token"):
        del s.rec["delivery_id"]
    if change.get("missing_token") or change.get("wrong_token"):
        row = s.row.copy()
        if change.get("missing_token"):
            del row["delivery_id"]
        else:
            row["delivery_id"] = "other-token"
        s.files.write_text(s.history.path, json.dumps(row) + "\n")
    record.update({k: v for k, v in change.items() if k not in special})
    if not change.get("missing_record"):
        s.files.write_text(s.home / (".session.json" if harness == "claude" else ".thread.json"), json.dumps(record))
    if change.get("wrong_terminal"):
        s.rec["started_at"] = 999
    if change.get("unassigned_terminal"):
        s.rec["address"] = None
    if change.get("missing_launch"):
        s.files.write_text(s.history.path, "")
    if change.get("unbound_launch"):
        s.files.write_text(s.history.path, json.dumps(s.row | {"conversation_id": None}) + "\n")
    if change.get("launch_team") or change.get("launch_seat"):
        s.files.write_text(s.history.path, json.dumps(s.row | {
            "team": change.get("launch_team", "m"), "seat": change.get("launch_seat", "a")}) + "\n")
    if change.get("newer_launch"):
        s.history.append(s.row | {"start_id": "start-b"})
    if completed:
        s.rec["no_turn"] = {"seq": 7, "prompt": None, "since": 900, "recovery": ["startup"]}
    if other_cause:
        s.rec["no_turn"].update(ordinary=True, recovery=["startup", "compaction"])
    if not completed:
        recovery_turn(s.rt, "a", s.rec, "idle", 1001)
        if s.result.api_error:
            assert s.rec["no_turn"] == {"seq": 7, "prompt": None, "since": 1001, "recovery": ["startup"]}
            assert s.rec["recovery_failed"] == "api_error"
            assert len([line for line in s.logs if line.startswith("fault:")]) == 1
        else:
            assert "no_turn" not in s.rec
            assert not [line for line in s.logs if line.startswith("fault:")]
    recovery_turn(s.rt, "a", s.rec, "idle", 10_000)
    if completed:
        assert "recovery_failed" not in s.rec
        assert s.rec["recovery_pending"] is False
        assert s.rec["last_completed_turn_started_at"] == (999 if change.get("fast") else 1100)
        if other_cause:
            assert s.rec["no_turn"]["recovery"] == ["compaction"]
            assert s.rec["no_turn"]["ordinary"] is True
            assert s.releases == []
        else:
            assert "no_turn" not in s.rec
            assert s.releases == ["a"]
    else:
        episode = deepcopy(s.rec["no_turn"])
        recovery_turn(s.rt, "a", s.rec, "idle", 10_001)
        assert s.rec["recovery_failed"] == "api_error"
        assert s.rec["recovery_pending"] is True
        if s.result.api_error:
            assert s.rec["last_completed_turn_started_at"] == 1050
            assert s.rec["recovery_failed"] == "api_error"
            assert episode == {"seq": 7, "prompt": None, "since": 1001, "recovery": ["startup"]}
            assert s.rec["delivery_id"] == "start-token"
            assert s.rt.store.get(queued) == queued_before
        else:
            assert "last_completed_turn_started_at" not in s.rec
        assert s.rec["no_turn"] == episode
        assert len([line for line in s.logs if line.startswith("fault:")]) == 1
        assert s.releases == []
    if not any(change.get(key) for key in ("missing_token", "missing_state_token", "wrong_token")):
        assert bool(s.reads) is read
    assert bool(s.calls) is read
    expected_data = (b"unrelated user turn completed without a delivery token" if change.get("intervening") else
                     b"two user turns carry [delivery start-token]" if change.get("duplicate") else b"bound transcript")
    assert all(data == expected_data and delivery_id == "start-token" and since is None
               for data, delivery_id, since in s.calls)


@pytest.mark.parametrize("variant,evidence,other_cause,completed,read", [
    pytest.param("bound", "completed", False, True, True, id="completed"),
    pytest.param("codex-bound", "completed", False, True, True, id="codex-hook-completed"),
    pytest.param("api-error", "completed", False, False, True, id="completed-api-error"),
    pytest.param("bound", "completed", True, True, True, id="completed-other-hold"),
    pytest.param("bound", "aborted", False, False, True, id="aborted"),
    pytest.param("bound", "none", False, False, True, id="no-turn"),
    pytest.param("old-start", "completed", False, False, False, id="unbound-start"),
    pytest.param("foreign-session", "completed", False, False, False, id="foreign-session"),
    pytest.param("missing-compact", "completed", False, False, False, id="missing-compact-record"),
    pytest.param("foreign-compact", "completed", False, False, False, id="foreign-compact-record"),
    pytest.param("wrong-delivered-at", "completed", False, True, True, id="display-time-not-authority"),
    pytest.param("fast", "completed", False, True, True, id="matching-before-ack"),
    pytest.param("intervening", "none", False, False, True, id="unrelated-completed-turn"),
    pytest.param("duplicate", "none", False, False, True, id="duplicate-token-markers"),
    pytest.param("missing-token", "completed", False, False, False, id="legacy-compact-token"),
    pytest.param("missing-state-token", "completed", False, False, False, id="missing-state-token"),
    pytest.param("wrong-token", "completed", False, False, False, id="mismatched-compact-token"),
    pytest.param("untracked", "completed", False, False, False, id="not-tracked"),
    pytest.param("not-last", "completed", False, False, False, id="not-last-delivery"),
    pytest.param("late-after-redeliver", "completed", True, True, True, id="late-after-redeliver"),
    pytest.param("ordinary", "completed", False, False, False, id="ordinary-message"),
])
def test_compaction_recovery_transcript_evidence(recovery_evidence_setup, variant, evidence, other_cause,
                                                 completed, read):
    from dan.scheduler.constants import RESUME_LINE
    from dan.scheduler.recovery_turn import compaction_recovery

    s = recovery_evidence_setup
    s.rec["harness"] = "codex" if variant == "codex-bound" else "claude"
    s.rec["recovery_failed"] = "api_error"
    record = ({"harness": "codex", "source": "compact", "start_id": "start-a", "thread_id": "conversation-a",
               "rollout": str(s.transcript)} if variant == "codex-bound" else
              {"start_id": "start-a", "session_id": "conversation-a", "transcript_path": str(s.transcript),
               "source": "compact"})
    if variant == "old-start":
        record["start_id"] = "old"
    if variant == "foreign-session":
        record["session_id"] = "foreign"
    s.files.write_text(s.home / (".thread.json" if variant == "codex-bound" else ".session.json"), json.dumps(record))
    delivered = "1970-01-01T00:18:00+00:00"
    compact = {"team": "m", "seat": "a", "start_id": "start-a", "kind": "compact", "delivered_at": delivered,
               "delivery_id": "compact-token"}
    if variant == "missing-token":
        del compact["delivery_id"]
    if variant == "wrong-token":
        compact["delivery_id"] = "other-token"
    if variant == "foreign-compact":
        compact["seat"] = "other"
    if variant == "wrong-delivered-at":
        compact["delivered_at"] = "1970-01-01T00:17:59+00:00"
    if variant != "missing-compact":
        s.files.append(s.history.path, json.dumps(compact) + "\n")
    from dan.fakes.clock import FakeClock

    s.rt.store.clock = FakeClock(1080)
    mid = s.rt.store.add("runtime", "loop", "RUNTIME", "a", "a",
                         "ordinary message" if variant == "ordinary" else RESUME_LINE)
    s.rt.store.mark(mid, "delivered")
    s.rec.update({"recovery_compaction": {"mid": mid, "start_id": "start-a", "delivered_at": delivered,
                                           "delivery_id": "compact-token"},
                  "refresh_mids": [] if variant == "untracked" else [mid],
                  "last_mids": [] if variant == "late-after-redeliver" else
                               [mid + 1] if variant == "not-last" else [mid], "delivered_at": 1080})
    s.result.status = evidence
    s.result.api_error = variant == "api-error"
    if s.result.api_error:
        s.rec["last_completed_turn_started_at"] = 1050
        marker = deepcopy(s.rec["recovery_compaction"])
        queued = s.rt.store.add("general", "sender", "NOTE", "a", "a", "queued work")
        queued_before = deepcopy(s.rt.store.get(queued))
    if evidence != "completed":
        s.result.turn_started_at = None
    if variant == "intervening":
        s.files.write_text(s.transcript, "unrelated user turn completed without a delivery token")
    if variant == "duplicate":
        s.files.write_text(s.transcript, "two user turns carry [delivery compact-token]")
    if variant == "fast":
        s.result.turn_started_at = datetime.fromtimestamp(1070, timezone.utc)
    if variant == "missing-state-token":
        del s.rec["recovery_compaction"]["delivery_id"]
    if completed:
        s.rec["no_turn"] = {"seq": 7, "prompt": None, "since": 900, "recovery": ["compaction"]}
    if other_cause:
        s.rec["no_turn"].update(ordinary=True, recovery=["startup", "compaction"])
    compaction_recovery(s.rt, "a", s.rec, "working" if s.result.api_error else "idle", 10_000)
    if completed:
        assert "recovery_failed" not in s.rec
        assert s.rec["last_completed_turn_started_at"] == (1070 if variant == "fast" else 1100)
        assert not s.rec.get("recovery_compaction")
        assert mid not in s.rec.get("refresh_mids", [])
        if other_cause:
            assert s.rec["no_turn"]["recovery"] == ["startup"]
            assert s.rec["no_turn"]["ordinary"] is True
            assert s.releases == []
        else:
            assert "no_turn" not in s.rec
    else:
        episode = deepcopy(s.rec["no_turn"])
        compaction_recovery(s.rt, "a", s.rec, "working" if s.result.api_error else "idle", 10_001)
        assert s.rec["recovery_failed"] == "api_error"
        assert s.rec["no_turn"] == episode
        assert s.rec["recovery_compaction"]["mid"] == mid
        if s.result.api_error:
            assert s.rec["last_completed_turn_started_at"] == 1050
            assert s.rec["recovery_failed"] == "api_error"
            assert episode["recovery"] == ["compaction"]
            assert s.rec["recovery_compaction"] == marker
            assert s.rec["refresh_mids"] == [mid]
            assert s.rec["last_mids"] == [mid]
            assert s.rt.store.get(mid)["state"] == "delivered"
            assert s.rt.store.get(queued) == queued_before
        assert len([line for line in s.logs if line.startswith("fault:")]) == 1
        assert s.releases == []
    if variant not in ("missing-token", "missing-state-token", "wrong-token"):
        assert bool(s.reads) is read
    assert bool(s.calls) is read
    expected_data = (b"unrelated user turn completed without a delivery token" if variant == "intervening" else
                     b"two user turns carry [delivery compact-token]" if variant == "duplicate" else b"bound transcript")
    assert all(data == expected_data and delivery_id == "compact-token" and since is None
               for data, delivery_id, since in s.calls)


@pytest.mark.parametrize("record,expected", [
    pytest.param({"starting_at": 995_000, "first_turn_seen": True, "recovery_pending": True}, False,
                 id="pending-despite-first-turn-and-elapsed-time"),
    pytest.param({"starting_at": 995_000, "first_turn_seen": False, "recovery_pending": True}, False,
                 id="pending-despite-elapsed-time"),
    pytest.param({"starting_at": 995_000, "first_turn_seen": True, "recovery_pending": False}, True,
                 id="recovery-complete"),
])
def test_ready_cold_start_recovery(record, expected):
    assert ready({"a": "idle"}, {"a": record}, "a", 1_000_000) is expected


@pytest.mark.parametrize("missing,status,awaiting,immediate", [
    pytest.param("hook", "working", False, False, id="missing-hook-working"),
    pytest.param("foreign", "idle", True, False, id="foreign-hook-awaiting"),
    pytest.param("reader", "working", False, False, id="missing-reader-working"),
    pytest.param("reader", "idle", True, False, id="missing-reader-awaiting"),
    pytest.param("aborted", "working", False, True, id="bound-aborted-working"),
])
def test_compaction_recovery_waits_for_ready_boundary(recovery_evidence_setup, missing, status, awaiting, immediate):
    from dan.fakes.clock import FakeClock
    from dan.scheduler.constants import RESUME_LINE
    from dan.scheduler.recovery_turn import compaction_recovery
    from dan.scheduler.refresh_in_progress import refresh_in_progress

    s = recovery_evidence_setup
    s.rec.update({"harness": "claude", "recovery_pending": False, "awaiting_turn": awaiting})
    if missing != "hook":
        s.files.write_text(s.home / ".session.json", json.dumps({
            "start_id": "start-a", "session_id": "foreign" if missing == "foreign" else "conversation-a",
            "transcript_path": str(s.transcript), "source": "compact"}))
    if missing == "reader":
        s.rt.turn_evidence = None
    if missing == "aborted":
        s.result.status = "aborted"
        s.result.turn_started_at = None
    delivered = "1970-01-01T00:18:00+00:00"
    s.history.append({"team": "m", "seat": "a", "start_id": "start-a", "kind": "compact",
                      "delivered_at": delivered, "delivery_id": "compact-token"})
    s.rt.store.clock = FakeClock(1080)
    mid = s.rt.store.add("runtime", "loop", "RUNTIME", "a", "a", RESUME_LINE)
    s.rt.store.mark(mid, "delivered")
    s.rec.update({"recovery_compaction": {"mid": mid, "start_id": "start-a", "delivered_at": delivered,
                                           "delivery_id": "compact-token"},
                  "refresh_mids": [mid], "last_mids": [mid], "delivered_at": 1080})

    compaction_recovery(s.rt, "a", s.rec, status, 10_000)
    if immediate:
        assert s.rec["no_turn"]["recovery"] == ["compaction"]
        assert len([line for line in s.logs if line.startswith("fault:")]) == 1
    else:
        assert "no_turn" not in s.rec
        assert not [line for line in s.logs if line.startswith("fault:")]
    assert s.rec["recovery_compaction"]["mid"] == mid
    assert refresh_in_progress(s.rt, s.rec)
    assert s.releases == []

    s.rec["awaiting_turn"] = False
    compaction_recovery(s.rt, "a", s.rec, "idle", 10_001)
    episode = deepcopy(s.rec["no_turn"])
    assert episode["recovery"] == ["compaction"]
    compaction_recovery(s.rt, "a", s.rec, "idle", 10_002)
    assert s.rec["no_turn"] == episode
    assert len([line for line in s.logs if line.startswith("fault:")]) == 1
    assert refresh_in_progress(s.rt, s.rec)
    assert s.releases == []


@pytest.mark.parametrize("recovery,existing_episode", [
    pytest.param(True, None, id="tracked-recovery"),
    pytest.param(False, None, id="regular-prompt"),
    pytest.param(True, "codex-binding", id="tracked-recovery-with-binding-episode"),
    pytest.param(True, "ordinary", id="tracked-recovery-with-ordinary-episode"),
])
def test_redeliver_recovery_no_turn(tmp_path, recovery, existing_episode):
    from dan.scheduler.constants import RESUME_LINE
    from dan.scheduler.runtime_redeliver import redeliver

    team = FakeTeam(tmp_path, ["a"])
    logs, sends = [], []
    rt = make_runtime(team, log=logs.append, store=loop.FakeStore(),
                      transport=SimpleNamespace(deliver=lambda *args: sends.append(args)))
    seat = team.session("a")
    mid = rt.store.add("runtime", "loop", "RUNTIME", "a", "a", RESUME_LINE if recovery else "ordinary prompt")
    rt.store.mark(mid, "delivered")
    state = {"a": {"refresh_mids": [mid] if recovery else [], "last_mids": [mid], "awaiting_turn": True}}
    if existing_episode:
        state["a"]["no_turn"] = {"seq": 7, "prompt": None, "since": 123}
        if existing_episode == "codex-binding":
            state["a"]["no_turn"]["recovery"] = existing_episode

    redeliver(rt, seat, mid, state)
    if recovery:
        assert state["a"].get("no_turn")
        episode = deepcopy(state["a"]["no_turn"])
        if existing_episode == "codex-binding":
            assert set(episode["recovery"]) == {"codex-binding", "compaction"}
        if existing_episode:
            assert "compaction" in episode["recovery"]
            assert {key: episode[key] for key in ("seq", "prompt", "since")} == {
                "seq": 7, "prompt": None, "since": 123,
            }
        assert rt.store.get(mid)["state"] == "delivered"
        redeliver(rt, seat, mid, state)
        assert state["a"]["no_turn"] == episode
        assert rt.store.get(mid)["state"] == "delivered"
        assert len([line for line in logs if line.startswith("fault:")]) == (0 if existing_episode else 1)
        assert rt.store.latest_id() == mid
        if existing_episode:
            from dan.scheduler.recovery_no_turn import clear_recovery_no_turn

            if existing_episode == "codex-binding":
                clear_recovery_no_turn(state["a"], "codex-binding")
                assert state["a"].get("no_turn")
                assert "compaction" in state["a"]["no_turn"]["recovery"]
                assert "codex-binding" not in state["a"]["no_turn"]["recovery"]
            clear_recovery_no_turn(state["a"], "compaction")
            if existing_episode == "ordinary":
                assert state["a"]["no_turn"] == {"seq": 7, "prompt": None, "since": 123}
            else:
                assert "no_turn" not in state["a"]
            assert rt.store.get(mid)["state"] == "delivered"
            assert rt.store.latest_id() == mid
    else:
        assert rt.store.get(mid)["state"] == "queued"
        assert "no_turn" not in state["a"]
    assert sends == []


@pytest.mark.parametrize("recovery,tracked,transport,expected,state", [
    pytest.param(True, True, "accepted", True, "delivered", id="tracked-resume-accepted"),
    pytest.param(False, True, "accepted", False, "delivered", id="ordinary-accepted"),
    pytest.param(True, False, "accepted", False, "delivered", id="untracked-resume-accepted"),
    pytest.param(True, True, "no-turn", False, "delivered", id="tracked-resume-no-acceptance"),
    pytest.param(True, True, "refused", False, "held", id="tracked-resume-refused"),
])
def test_deliver_compaction_recovery_binding(tmp_path, recovery, tracked, transport, expected, state):
    from dan.fakes.clock import FakeClock
    from dan.fakes.terminals import FakeTerminals
    from dan.model.errors import Refused
    from dan.scheduler.constants import RESUME_LINE
    from dan.scheduler.runtime_deliver import deliver
    from dan.team.team_launch_history import LaunchHistory

    team = FakeTeam(tmp_path, ["a"])
    terminal = FakeTerminals()
    address = terminal.run("seat", str(tmp_path), []).address
    sends = []

    def send(agent, text):
        sends.append((agent, text))
        if transport == "refused":
            raise Refused("not_taken")
        return transport == "accepted"

    rt = make_runtime(team, log=lambda _: None, store=loop.FakeStore(),
                      transport=SimpleNamespace(deliver=send), terminals=terminal, clock=FakeClock(1080))
    home = team.ports.seats.launch_target(team.team_json(), "a").session_dir
    history = LaunchHistory(rt.files, home)
    launch = {"team": "m", "seat": "a", "start_id": "start-a", "conversation_id": "conversation-a",
              "kind": "start", "started_at": "1970-01-01T00:16:40+00:00"}
    history.append(launch)
    mid = rt.store.add("runtime", "loop", "RUNTIME", "a", "a", RESUME_LINE if recovery else "ordinary prompt")
    rec = {"address": address, "started_at": 1000, "starting_at": 1000, "start_id": "start-a",
           "previous_address": None, "reason": None, "parent": None, "ended_at": None, "exit_code": None,
           "harness": "claude", "status": "working", "recovery_pending": False, "seq": 7,
           "refresh_mids": [mid] if tracked else []}
    deliver(rt, team.session("a"), [mid], {"a": rec})

    assert len(sends) == 1 and sends[0][0] == "a"
    text = sends[0][1]
    assert rt.store.get(mid)["state"] == state
    if expected:
        delivery_id = rec["recovery_compaction"]["delivery_id"]
        assert isinstance(delivery_id, str) and delivery_id
        assert text.startswith(RESUME_LINE)
        assert text[len(RESUME_LINE):].strip() == f"[delivery {delivery_id}]"
        assert text.count("[delivery ") == 1
        assert rec["recovery_compaction"] == {"mid": mid, "start_id": "start-a", "delivery_id": delivery_id,
                                              "delivered_at": "1970-01-01T00:18:00+00:00"}
        assert rec["launch_backlog"] == [{"seat_home": str(home), "record": {
            "team": "m", "seat": "a", "start_id": "start-a", "kind": "compact", "delivery_id": delivery_id,
            "delivered_at": "1970-01-01T00:18:00+00:00"}}]
    else:
        if not (recovery and tracked):
            assert text == (RESUME_LINE if recovery else "ordinary prompt")
        assert not rec.get("recovery_compaction")
        assert not rec.get("launch_backlog")
    assert history.current("m", "a", "start-a") == launch


def test_deliver_compaction_completed_before_clear(tmp_path):
    from dan.fakes.clock import FakeClock
    from dan.fakes.terminals import FakeTerminals
    from dan.scheduler.constants import RESUME_LINE
    from dan.team.team_launch_history import LaunchHistory
    from dan.transcripts.turn_evidence import turn_evidence
    from loop_support import seat_run

    team = FakeTeam(tmp_path, ["a"])
    terminals = FakeTerminals()
    address = terminals.run("seat", str(tmp_path), [], labels={"dan.team": team.product}).address
    terminals.report(address, "idle")
    sends, logs = [], []
    rt = make_runtime(team, log=logs.append, store=loop.FakeStore(), terminals=terminals, clock=FakeClock(1080),
                      transport=SimpleNamespace(deliver=lambda agent, text: sends.append((agent, text)) or True))
    rt.turn_evidence = turn_evidence
    home = team.ports.seats.launch_target(team.team_json(), "a").session_dir
    rt.files.ensure_folder(home)
    transcript = home / "conversation-a.jsonl"
    rt.files.write_text(transcript, "")
    history = LaunchHistory(rt.files, home)
    history.append({"team": "m", "seat": "a", "start_id": "start-a", "conversation_id": "conversation-a",
                    "kind": "start", "started_at": "1970-01-01T00:16:40+00:00"})
    rt.files.write_text(home / ".session.json", json.dumps({
        "team": "m", "seat": "a", "start_id": "start-a", "session_id": "conversation-a",
        "source": "startup", "transcript_path": str(transcript)}))
    mid = rt.store.add("runtime", "loop", "RUNTIME", "a", "a", RESUME_LINE)
    team.state = {"a": seat_run(address) | {"started_at": 1000, "starting_at": 1000, "start_id": "start-a",
                  "harness": "claude", "status": "idle", "sid": "conversation-a", "first_turn_seen": True,
                  "recovery_pending": False, "refresh_mids": [mid], "seq": 7}}
    rt.deliver(team.session("a"), [mid], team.state)
    delivery_id = team.state["a"]["recovery_compaction"]["delivery_id"]
    assert delivery_id and sends == [("a", f"{RESUME_LINE} [delivery {delivery_id}]")]
    assert rt.store.get(mid)["state"] == "delivered"
    rt.files.write_text(transcript, json.dumps({
        "type": "user", "timestamp": "1970-01-01T00:18:01+00:00",
        "message": {"role": "user", "content": sends[0][1]}}) + "\n" + json.dumps({
        "type": "system", "subtype": "turn_duration", "timestamp": "1970-01-01T00:18:02+00:00"}) + "\n")
    clear = home / "clear.jsonl"
    rt.files.write_text(clear, "")
    rt.files.write_text(home / ".session.json", json.dumps({
        "team": "m", "seat": "a", "start_id": "start-a", "session_id": "clear-a",
        "source": "clear", "transcript_path": str(clear)}))
    team.state["a"]["status"] = "working"
    rt.clock.sleep(3)
    rt.tick()
    rec = team.state["a"]
    assert history.latest_binding("m", "a", "start-a")["conversation_id"] == "clear-a"
    assert history.delivery("m", "a", "start-a", delivery_id)["transcript_path"] == str(transcript)
    assert rec["last_completed_turn_started_at"] == 1081
    assert not rec.get("recovery_compaction") and not rec.get("refresh_mids")
    assert not rec.get("no_turn") and not rec.get("awaiting_turn")
    assert not [line for line in logs if line.startswith("fault:")]


@pytest.mark.parametrize("kind,source", [
    pytest.param("start", "startup", id="startup"),
    pytest.param("resume", "resume", id="resume"),
])
def test_deliver_bound_ordinary_without_recovery_marker(tmp_path, kind, source):
    from pathlib import Path

    from dan.fakes.clock import FakeClock
    from dan.fakes.terminals import FakeTerminals
    from dan.team.team_launch_history import LaunchHistory
    from loop_support import seat_run

    team = FakeTeam(tmp_path, ["a"])
    terminals = FakeTerminals()
    address = terminals.run("seat", str(tmp_path), [], labels={"dan.team": team.product}).address
    terminals.report(address, "idle")
    sends = []
    rt = make_runtime(team, log=lambda _: None, store=loop.FakeStore(), terminals=terminals, clock=FakeClock(1080),
                      transport=SimpleNamespace(deliver=lambda agent, text: sends.append((agent, text)) or True))
    home = team.ports.seats.launch_target(team.team_json(), "a").session_dir
    rt.files.ensure_folder(home)
    transcript = home / "transcript.jsonl"
    rt.files.write_text(transcript, "completed ordinary conversation")
    history = LaunchHistory(rt.files, home)
    history.append({"team": "m", "seat": "a", "start_id": "start-a", "conversation_id": "conversation-a",
                    "kind": kind, "started_at": "1970-01-01T00:16:40+00:00"})
    rt.files.write_text(home / ".session.json", json.dumps({
        "team": "m", "seat": "a", "start_id": "start-a", "session_id": "conversation-a",
        "source": source, "transcript_path": str(transcript)}))
    history_before = rt.files.read_text(history.path)
    mid = rt.store.add("general", "sender", "NOTE", "a", "a", "ordinary mail")
    rec = seat_run(address) | {"started_at": 1000, "starting_at": 1000, "start_id": "start-a",
                               "harness": "claude", "status": "idle", "sid": "conversation-a",
                               "first_turn_seen": True, "recovery_pending": False, "refresh_mids": [], "seq": 7,
                               "deliveries": [{"mid": 99, "address": "other-terminal", "attempt": 2},
                                              {"mid": mid, "address": "old-terminal", "attempt": 1}]}

    rt.deliver(team.session("a"), [mid], {"a": rec})

    command = Path(__file__).resolve().parents[2] / "v2" / "bin" / "codeteam2"
    assert sends == [("a", f'[codeteam] #1 NOTE from sender to a:\nordinary mail\n'
                           f'(Reply or report with: {command} say /m.toml general Coord-a ANSWER sender "<text>")')]
    assert mid == 1
    assert rt.store.get(mid)["state"] == "delivered"
    assert rt.files.read_text(history.path) == history_before
    assert not rec.get("launch_backlog")
    assert not rec.get("pending_delivery")
    assert rec["deliveries"] == [{"mid": 99, "address": "other-terminal", "attempt": 2},
                                 {"mid": 1, "address": address, "attempt": 2}]


@pytest.mark.parametrize("recovery,accepted", [
    pytest.param(True, True, id="tracked-accepted"),
    pytest.param(True, False, id="tracked-not-accepted"),
    pytest.param(False, True, id="ordinary-accepted"),
])
def test_deliver_codex_hc_submission_boundary(tmp_path, recovery, accepted):
    from dan.fakes.clock import FakeClock
    from dan.scheduler.constants import RESUME_LINE
    from dan.scheduler.runtime_deliver import deliver
    from dan.team.team_launch_history import LaunchHistory

    team = FakeTeam(tmp_path, ["a"])
    team.t.m["harness"] = "codex"
    seat = team.session("a")
    seat.harness = "codex"
    terminal = CodexTerminal(IDLE)
    address = terminal.run("seat", str(tmp_path), []).address
    terminal.report(address, "idle")
    clock = FakeClock(1080)
    submissions, typed = [], []

    def queue(thread, text):
        clock.sleep(2)
        return False

    def submit(address, text):
        submissions.append((text, clock.now()))
        clock.sleep(2)
        if accepted:
            terminal.report(address, "working")

    type_text = terminal.type_text

    def typing(address, text):
        typed.append(text)
        type_text(address, text)
        clock.sleep(4)

    terminal.type_text = typing
    terminal.set_input(submit)
    rt = make_runtime(team, log=lambda _: None, store=loop.FakeStore(),
                      transport=SimpleNamespace(queue=queue), terminals=terminal, clock=clock)
    home = team.ports.seats.launch_target(team.team_json(), "a").session_dir
    LaunchHistory(rt.files, home).append({"team": "m", "seat": "a", "start_id": "start-a",
                                         "conversation_id": "conversation-a", "kind": "start",
                                         "started_at": "1970-01-01T00:16:40+00:00"})
    rt.files.write_text(home / ".thread.json", json.dumps({"thread_id": "conversation-a", "start_id": "start-a"}))
    mid = rt.store.add("runtime", "loop", "RUNTIME", "a", "a", RESUME_LINE if recovery else "ordinary prompt")
    rec = {"address": address, "started_at": 1000, "starting_at": 1000, "start_id": "start-a",
           "previous_address": None, "reason": None, "parent": None, "ended_at": None, "exit_code": None,
           "harness": "codex", "status": "idle", "recovery_pending": False, "seq": 7,
           "refresh_mids": [mid] if recovery else []}

    deliver(rt, seat, [mid], {"a": rec})

    assert submissions == [("\r", 1087)]
    if recovery and accepted:
        delivery_id = rec["recovery_compaction"]["delivery_id"]
        assert isinstance(delivery_id, str) and delivery_id
        assert len(typed) == 1 and typed[0].startswith(RESUME_LINE)
        assert typed[0][len(RESUME_LINE):].strip() == f"[delivery {delivery_id}]"
        assert typed[0].count("[delivery ") == 1
        assert rec["recovery_compaction"] == {"mid": mid, "start_id": "start-a", "delivery_id": delivery_id,
                                              "delivered_at": "1970-01-01T00:18:07+00:00"}
        assert rec["launch_backlog"] == [{"seat_home": str(home), "record": {
            "team": "m", "seat": "a", "start_id": "start-a", "kind": "compact", "delivery_id": delivery_id,
            "delivered_at": "1970-01-01T00:18:07+00:00"}}]
    else:
        if not recovery:
            assert typed == ["ordinary prompt"]
        assert not rec.get("recovery_compaction")
        assert not rec.get("launch_backlog")
    if accepted:
        assert rec["delivered_at"] == 1089
        assert rt.store.get(mid)["state"] == "delivered"


@pytest.mark.parametrize("start_id,history,queued", [
    pytest.param(None, "matching", False, id="missing-start-id"),
    pytest.param("older-start", "matching", False, id="stale-start-id"),
    pytest.param("current-start", "matching", True, id="hook-current-launch"),
    pytest.param("current-start", "missing", False, id="hook-missing-launch"),
    pytest.param("current-start", "foreign", False, id="hook-foreign-launch"),
])
@pytest.mark.parametrize("status", ["idle", "done"])
def test_deliver_codex_without_current_thread_record(tmp_path, start_id, history, queued, status):
    from dan.scheduler.runtime_deliver import deliver
    from dan.team.team_launch_history import LaunchHistory

    team = FakeTeam(tmp_path, ["a"])
    team.t.m["harness"] = "codex"
    seat = team.session("a")
    seat.harness = "codex"
    terminal = CodexTerminal(IDLE)
    address = terminal.run("seat", str(tmp_path), []).address
    terminal.report(address, status)
    logs, sends = [], []
    transport = SimpleNamespace(queue=lambda *args: sends.append(args) or True,
                                deliver=lambda *args: sends.append(args))
    rt = make_runtime(team, log=logs.append, store=loop.FakeStore(), transport=transport, terminals=terminal)
    folder = team.ports.seats.launch_target(team.team_json(), seat.key).session_dir
    record = {"harness": "codex", "source": "startup", "thread_id": "thread-a"}
    if start_id is not None:
        record["start_id"] = start_id
    rt.files.ensure_folder(folder)
    rt.files.write_text(folder / ".thread.json", json.dumps(record))
    if history != "missing":
        LaunchHistory(rt.files, folder).append({
            "team": "other" if history == "foreign" else "m", "seat": "a", "start_id": "current-start",
            "conversation_id": "thread-a", "kind": "resume", "started_at": "1970-01-01T00:16:40+00:00"})
    mid = rt.store.add("general", "sender", "NOTE", "a", "a", "queued work")
    state = {"a": {"address": address, "started_at": 1000, "starting_at": 1000, "start_id": "current-start",
                   "previous_address": None, "reason": None, "parent": None, "ended_at": None,
                   "exit_code": None, "first_turn_seen": True, "recovery_pending": False, "status": status}}
    before = rt.store.get(mid)

    deliver(rt, seat, [mid], state)
    if queued:
        assert len(sends) == 1
        assert sends[0][0] == "thread-a"
        assert "queued work" in sends[0][1]
        assert rt.store.get(mid)["state"] == "delivered"
        assert not state["a"].get("no_turn")
        assert terminal.sent == []
        return
    assert state["a"].get("no_turn")
    episode = state["a"]["no_turn"].copy()
    deliver(rt, seat, [mid], state)
    assert state["a"]["no_turn"] == episode
    assert len([line for line in logs if line.startswith("fault:")]) == 1
    assert rt.store.get(mid)["state"] == "queued"
    assert rt.store.get(mid)["attempts"] == before["attempts"]
    assert sends == []
    assert terminal.sent == []


@pytest.mark.parametrize("launch,previous,turns,foreign,expected", [
    pytest.param(1000, 1100, [(1100, "completed"), (1200, "completed")], False, 1200,
                 id="ordinary-completed-advances-to-turn-start"),
    pytest.param(1000, 1100, [(1200, "completed", True)], False, 1200,
                 id="ordinary-completed-api-error-advances"),
    pytest.param(1000, 1100, [(1100, "completed")], False, 1100, id="same-turn-does-not-advance"),
    pytest.param(1000, 1100, [(1050, "completed")], False, 1100, id="older-turn-does-not-advance"),
    pytest.param(1000, 1100, [(1100, "completed"), (1200, "aborted")], False, 1100,
                 id="aborted-turn-does-not-advance"),
    pytest.param(1000, 1100, [(1200, "completed")], True, 1100, id="foreign-binding-not-read"),
    pytest.param(2000, 1500, [(900, "completed"), (1100, "completed"), (2000, "completed")], False, 2000,
                 id="resumed-start-excludes-old-history"),
])
def test_record_verified_turn_start(recovery_evidence_setup, launch, previous, turns, foreign, expected):
    from dan.scheduler.recovery_evidence import record_verified_turn_start

    s = recovery_evidence_setup
    resumed = launch == 2000
    s.files.write_text(s.history.path, json.dumps(s.row | {
        "kind": "resume" if resumed else "start",
        "started_at": datetime.fromtimestamp(launch, timezone.utc).isoformat(),
    }) + "\n")
    s.files.write_text(s.home / ".session.json", json.dumps({
        "start_id": "start-a", "session_id": "foreign" if foreign else "conversation-a",
        "transcript_path": str(s.transcript), "source": "resume" if resumed else "startup",
    }))
    s.rec.update({"harness": "claude", "starting_at": launch, "started_at": launch,
                  "recovery_pending": False, "last_completed_turn_started_at": previous})
    before = deepcopy(s.rec)

    def evidence(data, *, since):
        s.calls.append((data, since))
        turn = next((turn for turn in turns if datetime.fromtimestamp(turn[0], timezone.utc) >= since), None)
        return SimpleNamespace(status=turn[1] if turn else "none",
                               turn_started_at=datetime.fromtimestamp(turn[0], timezone.utc) if turn else None,
                               api_error=turn[2] if turn and len(turn) > 2 else False)

    s.rt.turn_evidence = evidence
    record_verified_turn_start(s.rt, "a", s.rec)

    assert s.rec == before | {"last_completed_turn_started_at": expected}
    assert bool(s.reads) is not foreign
    assert bool(s.calls) is not foreign
    assert all(data == b"bound transcript" for data, _ in s.calls)


@pytest.mark.parametrize("change,accepted", [
    pytest.param({}, True, id="same-start-clear"),
    pytest.param({"team": "other"}, False, id="foreign-team"),
    pytest.param({"seat": "other"}, False, id="foreign-seat"),
    pytest.param({"start_id": "old"}, False, id="stale-start"),
    pytest.param({"start_id": None}, False, id="missing-start"),
    pytest.param({"session_id": None}, False, id="missing-session"),
    pytest.param({"session_id": "conversation-a"}, False, id="already-bound"),
    pytest.param({"transcript_path": "relative.jsonl"}, False, id="relative-transcript"),
    pytest.param({"source": "resume"}, False, id="not-clear"),
])
def test_tick_clear_session_authority(recovery_evidence_setup, tmp_path, change, accepted):
    from dan.fakes.clock import FakeClock
    from dan.fakes.terminals import FakeTerminals
    from dan.team.team_launch_history import LaunchHistory
    from loop_support import seat_run

    s = recovery_evidence_setup
    team = s.rt.team
    terminals = FakeTerminals()
    address = terminals.run("seat", str(tmp_path), [], labels={"dan.team": team.product}).address
    terminals.report(address, "idle")
    rt = make_runtime(team, log=s.logs.append, store=loop.FakeStore(), terminals=terminals, clock=FakeClock(1001))
    rt.turn_evidence = s.rt.turn_evidence
    history = LaunchHistory(rt.files, s.home)
    history.append(s.row)
    transcript = s.home / "clear.jsonl"
    rt.files.write_text(transcript, "new conversation")
    record = {"team": "m", "seat": "a", "start_id": "start-a", "session_id": "clear-a",
              "source": "clear", "transcript_path": str(transcript)} | change
    rt.files.write_text(s.home / ".session.json", json.dumps(record))
    team.state = {"a": seat_run(address) | s.rec | {"address": address, "harness": "claude", "status": "idle",
                                                    "recovery_pending": False, "awaiting_turn": False}}
    rt.tick()
    current = history.latest_binding("m", "a", "start-a")
    rows = [json.loads(line) for line in rt.files.read_text(history.path).splitlines()]
    assert rows[0] == history.current("m", "a", "start-a") == s.row
    if accepted:
        assert len(rows) == 2
        assert current == rows[-1]
        assert current["kind"] == "clear" and current["conversation_id"] == "clear-a"
        assert current["transcript_path"] == str(transcript)
        assert datetime.fromisoformat(current["observed_at"]).utcoffset().total_seconds() == 0
        terminals.report(address, "working")
        rt.tick()
        terminals.report(address, "idle")
        rt.tick()
        assert (b"new conversation", None, datetime.fromtimestamp(1000, timezone.utc)) in s.calls
    else:
        assert rows == [s.row]
        assert current == s.row


def test_tick_clear_preserves_delivery_binding_and_releases_no_turn(tmp_path):
    import re

    from dan.fakes.clock import FakeClock
    from dan.fakes.terminals import FakeTerminals
    from dan.scheduler.recovery_evidence import recovery_evidence
    from dan.team.team_launch_history import LaunchHistory
    from loop_support import seat_run

    team = FakeTeam(tmp_path, ["a"])
    clock = FakeClock(10_000)
    terminals = FakeTerminals()
    address = terminals.run("seat", str(tmp_path), [], labels={"dan.team": team.product}).address
    terminals.report(address, "idle")
    sends, logs, reads = [], [], []
    rt = make_runtime(team, log=logs.append, store=loop.FakeStore(), terminals=terminals, clock=clock,
                      transport=SimpleNamespace(deliver=lambda agent, text: sends.append((agent, text)) or True))
    home = team.ports.seats.launch_target(team.team_json(), "a").session_dir
    rt.files.ensure_folder(home)
    startup, clear_a, clear_b = (home / name for name in ("startup.jsonl", "clear-a.jsonl", "clear-b.jsonl"))
    rt.files.write_text(startup, "completed start-token")
    rt.files.write_text(clear_a, "completed start-token")
    rt.files.write_text(clear_b, "")
    history = LaunchHistory(rt.files, home)
    launch = {"team": "m", "seat": "a", "start_id": "start-a", "conversation_id": "startup",
              "kind": "start", "started_at": "1970-01-01T00:16:40+00:00", "delivery_id": "start-token"}
    history.append(launch)
    rec = seat_run(address) | {"started_at": 1000, "starting_at": 1000, "start_id": "start-a",
                               "harness": "claude", "status": "idle", "sid": "startup", "delivery_id": "start-token",
                               "recovery_pending": True, "awaiting_turn": True, "first_turn_seen": False, "seq": 7}
    team.state = {"a": rec}

    def evidence(data, *, delivery_id=None, since=None):
        reads.append((data, delivery_id, since))
        completed = delivery_id is not None and f"completed {delivery_id}".encode() in data
        return SimpleNamespace(status="completed" if completed else "none",
                               turn_started_at=datetime.fromtimestamp(1100, timezone.utc) if completed else None,
                               api_error=False)

    rt.turn_evidence = evidence
    rt.files.write_text(home / ".session.json", json.dumps({
        "team": "m", "seat": "a", "start_id": "start-a", "session_id": "startup",
        "source": "startup", "transcript_path": str(startup)}))
    assert recovery_evidence(rt, "a", rec) == ("completed", 1100)
    reads.clear()
    rt.files.write_text(startup, "pending")
    rt.files.write_text(home / ".session.json", json.dumps({
        "team": "m", "seat": "a", "start_id": "start-a", "session_id": "clear-a",
        "source": "clear", "transcript_path": str(clear_a)}))
    rt.tick()
    binding_a = history.latest_binding("m", "a", "start-a")
    assert history.current("m", "a", "start-a") == launch
    assert binding_a["kind"] == "clear" and binding_a["conversation_id"] == "clear-a"
    assert binding_a["transcript_path"] == str(clear_a)
    assert datetime.fromisoformat(binding_a["observed_at"]).utcoffset().total_seconds() == 0
    assert rt.files.read_text(history.path).splitlines()[0] == json.dumps(launch)
    assert team.state["a"].get("no_turn")
    assert "recovery" not in team.state["a"]["no_turn"]
    assert not any(data == b"completed start-token" and token == "start-token" for data, token, _ in reads)
    assert len([line for line in logs if line.startswith("fault:")]) == 1
    rt.tick()
    assert len([line for line in logs if line.startswith("fault:")]) == 1
    assert sends == []

    terminals.report(address, "working")
    rt.tick()
    assert "no_turn" not in team.state["a"]
    assert sends == []
    terminals.report(address, "idle")
    rt.tick()
    mid = rt.store.add("general", "sender", "NOTE", "a", "a", "ordinary mail after clear")
    rt.deliver(team.session("a"), [mid], team.state)
    assert rt.store.get(mid)["state"] == "delivered"
    assert len(sends) == 1 and "ordinary mail after clear" in sends[0][1]
    match = re.search(r"\[delivery ([^\]\s]+)\]", sends[0][1])
    assert match is not None
    delivery_id = match.group(1)
    assert LaunchHistory.settle(rt.files, logs.append, "a", team.state["a"])
    rows = [json.loads(line) for line in rt.files.read_text(history.path).splitlines()]
    delivery_rows = [i for i, row in enumerate(rows) if row.get("delivery_id") == delivery_id]
    assert len(delivery_rows) == 1
    assert rows.index(binding_a) <= delivery_rows[0]
    assert rows[delivery_rows[0]]["conversation_id"] == "clear-a"
    assert rows[delivery_rows[0]]["transcript_path"] == str(clear_a)
    assert history.latest_binding("m", "a", "start-a")["conversation_id"] == "clear-a"
    terminals.report(address, "working")
    rt.tick()

    rt.files.write_text(clear_a, "pending")
    rt.files.write_text(clear_b, f"completed {delivery_id}")
    rt.files.write_text(home / ".session.json", json.dumps({
        "team": "m", "seat": "a", "start_id": "start-a", "session_id": "clear-b",
        "source": "clear", "transcript_path": str(clear_b)}))
    terminals.report(address, "idle")
    rt.tick()
    assert history.latest_binding("m", "a", "start-a")["conversation_id"] == "clear-b"
    assert team.state["a"].get("no_turn")
    assert rt.store.get(mid)["state"] == "delivered"
    assert len(sends) == 1
    assert len([line for line in logs if line.startswith("fault:")]) == 2
    rt.tick()
    assert len(sends) == 1
    assert len([line for line in logs if line.startswith("fault:")]) == 2
    assert not any(data == f"completed {delivery_id}".encode() and token == delivery_id
                   for data, token, _ in reads)

    terminals.report(address, "working")
    rt.tick()
    terminals.report(address, "idle")
    rt.tick()
    later = rt.store.add("general", "sender", "NOTE", "a", "a", "ordinary mail after second clear")
    rt.deliver(team.session("a"), [later], team.state)
    assert rt.store.get(later)["state"] == "delivered"
    assert len(sends) == 2 and "ordinary mail after second clear" in sends[1][1]
    later_match = re.search(r"\[delivery ([^\]\s]+)\]", sends[1][1])
    assert later_match is not None
    later_id = later_match.group(1)
    assert later_id != delivery_id
    assert LaunchHistory.settle(rt.files, logs.append, "a", team.state["a"])
    later_rows = [json.loads(line) for line in rt.files.read_text(history.path).splitlines()
                  if json.loads(line).get("delivery_id") == later_id]
    assert len(later_rows) == 1
    assert later_rows[0]["conversation_id"] == "clear-b"
    assert later_rows[0]["transcript_path"] == str(clear_b)


def test_tick_clear_restart_after_history_before_state(recovery_evidence_setup, tmp_path):
    from dan.fakes.clock import FakeClock
    from dan.fakes.terminals import FakeTerminals
    from dan.team.team_launch_history import LaunchHistory
    from loop_support import seat_run

    s = recovery_evidence_setup
    team = s.rt.team
    terminals = FakeTerminals()
    address = terminals.run("seat", str(tmp_path), [], labels={"dan.team": team.product}).address
    terminals.report(address, "idle")
    logs, sends = [], []
    transport = SimpleNamespace(deliver=lambda agent, text: sends.append((agent, text)) or True)
    rt = make_runtime(team, log=logs.append, store=loop.FakeStore(), terminals=terminals,
                      clock=FakeClock(1001), transport=transport)
    rt.turn_evidence = s.rt.turn_evidence
    history = LaunchHistory(rt.files, s.home)
    history.append(s.row)
    clear = s.home / "clear.jsonl"
    rt.files.write_text(clear, "pending")
    history.append({"team": "m", "seat": "a", "start_id": "start-a", "kind": "clear",
                    "conversation_id": "clear-a", "transcript_path": str(clear),
                    "observed_at": "1970-01-01T00:16:41+00:00"})
    rows = rt.files.read_text(history.path)
    rt.files.write_text(s.home / ".session.json", json.dumps({
        "team": "m", "seat": "a", "start_id": "start-a", "session_id": "clear-a",
        "source": "clear", "transcript_path": str(clear)}))
    team.state = {"a": seat_run(address) | s.rec | {"address": address, "harness": "claude", "status": "idle"}}
    rt.tick()
    assert team.state["a"].get("no_turn")
    assert "recovery" not in team.state["a"]["no_turn"]
    assert len([line for line in logs if line.startswith("fault:")]) == 1
    assert rt.files.read_text(history.path) == rows
    assert sends == []
    rt.tick()
    assert len([line for line in logs if line.startswith("fault:")]) == 1
    terminals.report(address, "working")
    rt.tick()
    assert "no_turn" not in team.state["a"]
    restarted = make_runtime(team, log=logs.append, store=rt.store, terminals=terminals,
                             clock=FakeClock(1002), transport=transport)
    restarted.turn_evidence = s.rt.turn_evidence
    restarted.tick()
    assert "no_turn" not in team.state["a"]
    assert rt.files.read_text(history.path) == rows
    assert len([line for line in logs if line.startswith("fault:")]) == 1
    assert sends == []


def test_tick_clear_after_observed_startup_proves_original(recovery_evidence_setup, tmp_path):
    from dan.fakes.clock import FakeClock
    from dan.fakes.terminals import FakeTerminals
    from dan.team.team_launch_history import LaunchHistory
    from loop_support import seat_run

    s = recovery_evidence_setup
    team = s.rt.team
    terminals = FakeTerminals()
    address = terminals.run("seat", str(tmp_path), [], labels={"dan.team": team.product}).address
    terminals.report(address, "working")
    logs, reads = [], []
    rt = make_runtime(team, log=logs.append, store=loop.FakeStore(), terminals=terminals, clock=FakeClock(1001))
    history = LaunchHistory(rt.files, s.home)
    history.append(s.row)
    rt.files.write_text(s.transcript, "pending")

    def evidence(data, *, delivery_id=None, since=None):
        reads.append((data, delivery_id))
        completed = data == b"completed original" and delivery_id == "start-token"
        return SimpleNamespace(status="completed" if completed else "none",
                               turn_started_at=datetime.fromtimestamp(1100, timezone.utc) if completed else None,
                               api_error=False)

    rt.turn_evidence = evidence
    team.state = {"a": seat_run(address) | s.rec | {"address": address, "harness": "claude", "status": "working"}}
    rt.files.write_text(s.home / ".session.json", json.dumps({
        "team": "m", "seat": "a", "start_id": "start-a", "session_id": "conversation-a",
        "source": "startup", "transcript_path": str(s.transcript)}))
    rt.tick()
    assert team.state["a"]["recovery_pending"]
    clear = s.home / "clear.jsonl"
    rt.files.write_text(s.transcript, "completed original")
    rt.files.write_text(clear, "completed clear")
    rt.files.write_text(s.home / ".session.json", json.dumps({
        "team": "m", "seat": "a", "start_id": "start-a", "session_id": "clear-a",
        "source": "clear", "transcript_path": str(clear)}))
    terminals.report(address, "idle")
    rt.tick()
    assert history.latest_binding("m", "a", "start-a")["conversation_id"] == "clear-a"
    assert not team.state["a"].get("recovery_pending")
    assert "no_turn" not in team.state["a"]
    assert (b"completed original", "start-token") in reads
    assert (b"completed clear", "start-token") not in reads
    assert not [line for line in logs if line.startswith("fault:")]


@pytest.mark.parametrize("failure", ["append", "contradictory-path", "missing-session-record"])
def test_deliver_clear_binding_failure_holds_without_spam(recovery_evidence_setup, tmp_path, failure):
    from dan.fakes.clock import FakeClock
    from dan.fakes.terminals import FakeTerminals
    from dan.team.team_launch_history import LaunchHistory
    from loop_support import seat_run

    s = recovery_evidence_setup
    team = s.rt.team
    terminals = FakeTerminals()
    address = terminals.run("seat", str(tmp_path), [], labels={"dan.team": team.product}).address
    terminals.report(address, "idle")
    sends, logs = [], []
    rt = make_runtime(team, log=logs.append, store=loop.FakeStore(), terminals=terminals, clock=FakeClock(1001),
                      transport=SimpleNamespace(deliver=lambda agent, text: sends.append((agent, text)) or True))
    history = LaunchHistory(rt.files, s.home)
    history.append(s.row)
    clear = s.home / "clear.jsonl"
    rt.files.write_text(clear, "pending")
    if failure != "append":
        history.append({"team": "m", "seat": "a", "start_id": "start-a", "kind": "clear",
                        "conversation_id": "clear-a", "transcript_path": str(clear),
                        "observed_at": "1970-01-01T00:16:41+00:00"})
        if failure == "contradictory-path":
            clear = s.home / "different.jsonl"
            rt.files.write_text(clear, "pending")
    else:
        class FailingHistoryFiles:
            def __init__(self, files):
                self.files = files

            def __getattr__(self, name):
                return getattr(self.files, name)

            def append(self, path, data, **kwargs):
                if path == history.path:
                    raise OSError("history unavailable")
                return self.files.append(path, data, **kwargs)

        rt.files = FailingHistoryFiles(rt.files)
    if failure != "missing-session-record":
        rt.files.write_text(s.home / ".session.json", json.dumps({
            "team": "m", "seat": "a", "start_id": "start-a", "session_id": "clear-a",
            "source": "clear", "transcript_path": str(clear)}))
    team.state = {"a": seat_run(address) | s.rec | {"address": address, "harness": "claude", "status": "idle",
                                                    "recovery_pending": False, "awaiting_turn": False}}
    mid = rt.store.add("general", "sender", "NOTE", "a", "a", "must wait")
    rt.deliver(team.session("a"), [mid], team.state)
    rt.deliver(team.session("a"), [mid], team.state)
    assert sends == []
    assert rt.store.get(mid)["state"] in ("queued", "held")
    assert len([line for line in logs if line.startswith("fault:")]) == 1
