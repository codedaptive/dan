# codechi:test zut
import importlib
import json
from pathlib import Path
from types import MethodType, SimpleNamespace

import pytest

from dan.testing import scheduler as loop
from dan.transcripts.codex_turn import CodexTurn


@pytest.fixture
def memory_files():
    data = {}

    def read_text(path, **kwargs):
        try:
            return data[str(path)]
        except KeyError:
            raise FileNotFoundError(str(path)) from None

    return SimpleNamespace(data=data, read_text=read_text,
                           read_bytes=lambda path, offset=0: read_text(path).encode()[offset:],
                           info=lambda path: SimpleNamespace(size=len(read_text(path).encode())),
                           exists=lambda path: str(path) in data, expanduser=lambda path, **kw: "/home/test")


@pytest.fixture
def turn_source(memory_files, monkeypatch):
    from dan.scheduler.runtime_transcript import transcript

    calls = []
    records = [None]

    def read_codex_turn(files, rollout_path, tail=400_000):
        calls.append((str(rollout_path), tail))
        return records[0]

    monkeypatch.setattr(importlib.import_module("dan.seat.read_codex_turn"), "read_codex_turn", read_codex_turn)
    rt = SimpleNamespace(files=memory_files, log=[].append)
    rt.transcript = MethodType(transcript, rt)
    session = Path("/seat")
    rollout = Path("/rollout.jsonl")
    memory_files.data[str(session / ".thread.json")] = json.dumps({"thread_id": "thread-a", "rollout": str(rollout)})
    claude = Path("/sid-a.jsonl")

    def source(harness, result):
        records[0] = result if harness == "codex" else None
        decoy = [{"type": "assistant", "timestamp": "1970-01-01T00:00:20Z",
                  "message": {"model": "claude-decoy"}}]
        memory_files.data[str(claude)] = "".join(json.dumps(row) + "\n" for row in (result if harness == "claude" else decoy))
        rec = {"harness": harness, "session_dir": str(session), "sid": "sid-a", "transcript": str(claude)}
        return rt.transcript(rec)

    return rt, source, calls, rollout


@pytest.mark.parametrize("harness,rows,expected", [
    pytest.param("claude", [{"type": "assistant", "timestamp": "1970-01-01T00:00:20Z",
                             "message": {"model": "claude-model"}}], (20.0, "claude-model"), id="claude-answer"),
    pytest.param("codex", CodexTurn(120, 10.0, None, "gpt-5", "done", 0.25, {"remaining": 7}, 20.0, 21.0),
                 (20.0, "gpt-5"), id="codex-answer"),
    pytest.param("codex", CodexTurn(120, 10.0, "rate limit", "gpt-5", "", None, None, 20.0, 21.0),
                 None, id="codex-error"),
    pytest.param("codex", None, None, id="codex-missing-no-fallback"),
])
def test_finished_turn_uses_seat_source(turn_source, harness, rows, expected):
    from dan.scheduler.finished_turn import finished_turn

    rt, source, calls, rollout = turn_source
    assert finished_turn(rt.files, source(harness, rows)) == expected
    if harness == "codex":
        assert calls and all(call == (str(rollout), 400_000) for call in calls)
    else:
        assert calls == []


@pytest.mark.parametrize("harness,result,since,expected", [
    pytest.param("codex", CodexTurn(120, 10.0, None, "gpt-5", "done", None, None, 20.0, 21.0),
                 20.0, True, id="answer-at-boundary"),
    pytest.param("codex", CodexTurn(120, 10.0, None, "gpt-5", "done", None, None, 20.0, 21.0),
                 20.5, False, id="end-after-boundary-is-not-answer"),
    pytest.param("codex", None, 10.0, False, id="missing-no-claude-fallback"),
    pytest.param("claude", [{"type": "assistant", "timestamp": "1970-01-01T00:00:20Z",
                             "message": {"model": "claude-model"}}], 20.0, True, id="claude-boundary"),
])
def test_answered_since_uses_answer_timestamp(turn_source, harness, result, since, expected):
    from dan.scheduler.answered_since import answered_since

    rt, source, _, _ = turn_source
    assert answered_since(rt.files, source(harness, result), since) is expected


@pytest.mark.parametrize("harness,rows,is_error", [
    pytest.param("claude", [{"type": "assistant", "isApiErrorMessage": error, "message": {"model": "model"}}],
                 error, id=f"claude-{'error' if error else 'answer'}")
    for error in (False, True)
] + [
    pytest.param("codex", CodexTurn(120, 10.0, error, "gpt-5", "", None, None, 20.0, 21.0),
                 error is not None, id=f"codex-{'error' if error else 'answer'}")
    for error in (None, "rate limit")
] + [pytest.param("codex", None, False, id="codex-missing-no-fallback")])
def test_ended_on_api_error_uses_seat_source(turn_source, harness, rows, is_error):
    from dan.scheduler.ended_on_api_error import ended_on_api_error

    rt, source, calls, rollout = turn_source
    assert ended_on_api_error(rt.files, source(harness, rows)) is is_error
    if harness == "codex":
        assert calls and all(call == (str(rollout), 400_000) for call in calls)
    else:
        assert calls == []


@pytest.fixture
def command_seat(memory_files):
    from dan.scheduler.runtime_transcript import transcript

    logs = []
    rt = SimpleNamespace(files=memory_files, clock=SimpleNamespace(now=lambda: 200.0),
                         store=loop.FakeStore(), log=logs.append,
                         team=SimpleNamespace(cfg={}, dir=Path("/team"), idle_mode="compact"))
    rt.transcript = MethodType(transcript, rt)
    seat = SimpleNamespace(key="a", display="A", harness="codex", cwd=Path("/project"), kind="staff")
    state = {"a": {"harness": "codex", "session_dir": "/session", "sid": "sid-a"}}
    return rt, seat, state, logs


def test_codex_idle_clear_is_off_and_logged_once(command_seat):
    from dan.scheduler.runtime_idle_clear import idle_clear

    rt, seat, state, logs = command_seat
    for _ in range(2):
        assert idle_clear(rt, {"a": "idle"}, {}, state, rt.clock.now(), set(), {"a": seat}) == []
    assert len([line for line in logs if "clear" in line.lower() and "codex" in line.lower()]) == 1
    assert rt.store.pending() == []


def test_codex_model_switch_is_off_and_logged_once(command_seat):
    from dan.scheduler.runtime_model_switch import model_switch

    rt, seat, state, logs = command_seat
    for _ in range(2):
        model_switch(rt, seat, state, "working")
    assert len([line for line in logs if "model" in line.lower() and "codex" in line.lower()]) == 1
    assert rt.store.pending() == []
    assert not state["a"].get("model_switch")


def test_codex_api_retry_is_off_and_logged_once(command_seat):
    from dan.scheduler.runtime_api_retry import api_retry

    rt, seat, state, logs = command_seat
    for _ in range(2):
        api_retry(rt, seat, state, "working")
    assert len([line for line in logs if "retry" in line.lower() and "codex" in line.lower()]) == 1
    assert rt.store.pending() == []
    assert not state["a"].get("api_retry")


def test_codex_dead_helper_check_is_off_and_recorded(command_seat):
    from dan.scheduler.runtime_hung_helpers import hung_helpers

    rt, seat, state, _ = command_seat
    state["a"]["helpers_checked_at"] = rt.clock.now() - 120
    hung_helpers(rt, seat, state, "working")
    assert "hung and dead-helper checks" in state["a"]["codex_off"]
    assert rt.store.pending() == []


@pytest.mark.parametrize("harness", ["claude", "codex"])
def test_queue_refresh_sends_commands_for_harness(command_seat, harness):
    from dan.scheduler.queue_refresh import queue_refresh

    rt, seat, state, _ = command_seat
    seat.key = "loop-alpha"
    state[seat.key] = state.pop("a")
    seat.harness = state[seat.key]["harness"] = harness
    rt.files.data[str(seat.cwd / ".claude/commands/seat-resume.md")] = "resume steps"
    rt.files.data[str(seat.cwd / ".claude/skills/refocus/SKILL.md")] = "refocus steps"
    assert queue_refresh(rt, seat, state, ("/seat-resume loop-alpha", "/refocus"), 100.0, 42, "refresh")
    bodies = [row["body"] for row in rt.store.pending(seat.key)]
    assert len(bodies) == 2
    if harness == "codex":
        assert all(not body.startswith("/") and "steps" in body.lower() for body in bodies)
        assert ".claude/commands/seat-resume.md" in bodies[0]
        assert "loop-alpha" in bodies[0]
        assert ".claude/skills/refocus/SKILL.md" in bodies[1]
    else:
        assert bodies == ["/seat-resume loop-alpha", "/refocus"]


@pytest.mark.parametrize("harness", ["claude", "codex"])
@pytest.mark.parametrize("skill_present", [True, False], ids=["skill-present", "skill-absent"])
def test_refresh_at_point_queues_compact_and_resume(command_seat, harness, skill_present):
    from dan.scheduler.runtime_refresh_at_point import refresh_at_point

    rt, seat, state, _ = command_seat
    seat.harness = state["a"]["harness"] = harness
    rt.files.data[str(rt.team.dir / "launch/a.sh")] = f"export CODETEAM_SWT='{rt.team.dir / 'work'}'\n"
    rt.files.data[str(rt.team.dir / "ledger/ctx-state.json")] = json.dumps({
        "session": "sid-a", "prompted": 100.0, "at": 364_000,
    })
    if skill_present:
        rt.files.data[str(rt.team.dir / "claude/skills/seat-resume/SKILL.md")] = "resume steps"
    assert refresh_at_point(rt, {"a": "idle"}, state, 100.0, set(), {"a": seat}) == ["a"]
    rows = rt.store.pending("a")
    bodies = [row["body"] for row in rows]
    assert len(bodies) == 2
    assert [row["kind"] for row in rows] == ["RUNTIME", "RUNTIME"]
    assert state["a"]["refresh_mids"] == [row["id"] for row in rows]
    if harness == "codex":
        assert bodies[0] == "/compact"
    else:
        assert bodies[0].startswith("/compact ")
    assert "team/claude/skills/seat-resume/SKILL.md" in bodies[1]
    resume = bodies[1].lower()
    charter = resume.index("charter")
    handoff = resume.index("handoff --read")
    moot = resume.index("moot", handoff)
    assert charter < handoff < moot
    assert "own" in resume[max(handoff + len("handoff --read"), moot - 80):moot + 80]


@pytest.mark.parametrize("result,cost,quota", [
    pytest.param(CodexTurn(120, 10.0, None, None, "done", 0.5, {"remaining": 4}, 20.0, 21.0),
                 0.5, {"remaining": 4}, id="timed"),
    pytest.param(CodexTurn(120, 10.0, None, None, "done", 0.25, {"remaining": 7}),
                 0.25, {"remaining": 7}, id="untimed"),
])
def test_record_turn_preserves_codex_cost_and_quota(turn_source, result, cost, quota):
    from dan.scheduler.runtime_record_turn import record_turn

    rt, source, _, _ = turn_source
    source("codex", result)
    rec = {"harness": "codex", "session_dir": "/seat"}
    record_turn(rt, "a", rec)
    assert rec["cost"] == cost
    assert rec["quota"] == quota


@pytest.mark.parametrize("result,held,recovery", [
    pytest.param(CodexTurn(120, 10.0, None, "gpt-5", "done", None, None, 19.0, None),
                 True, False, id="turn-without-end-held"),
    pytest.param(None, False, False, id="unavailable-turn"),
    pytest.param(CodexTurn(120, 10.0, None, "gpt-5", "done", None, None, 19.0, 20.0),
                 True, False, id="end-at-delivery-held"),
    pytest.param(CodexTurn(120, 10.0, None, "gpt-5", "done", None, None, 19.0, 21.0),
                 False, False, id="end-after-delivery-released"),
    pytest.param(CodexTurn(120, 10.0, None, "gpt-5", "done", None, None, 19.0, 21.0),
                 True, True, id="recovery-generic-end-held"),
    pytest.param(CodexTurn(120, 10.0, None, "gpt-5", "", None, None, None, 21.0),
                 True, True, id="recovery-aborted-end-held"),
    pytest.param(None, True, True, id="recovery-unavailable-turn-held"),
])
def test_refresh_in_progress_uses_codex_turn_end(turn_source, result, held, recovery):
    from dan.scheduler.constants import RESUME_LINE
    from dan.scheduler.refresh_in_progress import refresh_in_progress

    rt, source, _, _ = turn_source
    source("codex", result)
    rt.store = loop.FakeStore()
    mid = rt.store.add("runtime", "loop", "RUNTIME", "a", "a", RESUME_LINE if recovery else "/compact")
    rt.store.mark(mid, "delivered")
    rec = {"harness": "codex", "session_dir": "/seat", "refresh_mids": [mid],
           "last_mids": [mid], "delivered_at": 20.0}
    assert refresh_in_progress(rt, rec) is held


@pytest.mark.parametrize("ctx,prompt,turn_end_at,expected", [
    pytest.param(120, 10.0, 21.0, (21.0, 120, 10.0), id="prompt-present-timed"),
    pytest.param(0, None, None, (None, 0, None), id="prompt-absent-untimed"),
])
def test_transcript_usage_reads_codex_object(turn_source, ctx, prompt, turn_end_at, expected):
    from dan.scheduler.transcript_usage import transcript_usage

    rt, source, _, _ = turn_source
    turn = CodexTurn(ctx, prompt, None, "gpt-5", "done", None, None, 20.0, turn_end_at)
    assert transcript_usage(rt.files, source("codex", turn)) == expected


@pytest.mark.parametrize("model", ["gpt-5", None])
def test_last_request_model_reads_codex_object(turn_source, model):
    from dan.scheduler.last_request_model import last_request_model

    rt, source, _, _ = turn_source
    turn = CodexTurn(120, 10.0, "rate limit", model, "", None, None, 20.0, 21.0)
    assert last_request_model(rt.files, source("codex", turn)) == model
