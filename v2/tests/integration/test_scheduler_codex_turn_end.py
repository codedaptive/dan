# codechi:test zit
import importlib
import json

import pytest

from dan.testing import scheduler as loop
from dan.testing.scheduler_team import FakeTeam
from loop_support import make_runtime


@pytest.mark.parametrize("harness,prompt,thread_present,refresh,ended,awaiting,answered", [
    pytest.param("codex", 10, True, False, True, False, True, id="codex-ended"),
    pytest.param("codex", 10, True, True, True, False, True, id="refresh-ended-after-delivery"),
    pytest.param("codex", 10, True, 21.0, False, True, True, id="refresh-end-at-delivery-held"),
    pytest.param("codex", 20, True, "prompt", True, False, True, id="untracked-recent-prompt-clears-awaiting"),
    pytest.param("codex", None, True, False, False, False, False, id="missing-rollout-no-claude-fallback"),
    pytest.param("codex", None, False, False, False, False, False, id="missing-thread-no-claude-fallback"),
    pytest.param("claude", None, True, False, True, False, True, id="claude-unchanged"),
])
def test_between_turns_uses_the_seats_turn_source(tmp_path, monkeypatch, harness, prompt, thread_present,
                                                  refresh, ended, awaiting, answered):
    calls = []
    module = importlib.import_module("dan.seat.read_codex_turn")
    real_read_codex_turn = module.read_codex_turn

    def read_codex_turn(files, rollout_path, tail=400_000):
        calls.append((rollout_path, tail))
        return real_read_codex_turn(files, rollout_path, tail)

    monkeypatch.setattr(module, "read_codex_turn", read_codex_turn)
    team = FakeTeam(tmp_path, ["a"])
    rt = make_runtime(team, log=[].append)
    session_dir = tmp_path / "session"
    rollout = tmp_path / "codex-rollout.jsonl"
    if prompt is not None:
        records = [
            {"type": "turn_context", "payload": {"model": "gpt-5"}},
            {"type": "response_item", "timestamp": f"1970-01-01T00:00:{prompt:02d}Z", "payload": {
                "type": "message", "role": "user", "content": [{"type": "input_text", "text": "[codeteam] hello"}]}},
            {"type": "response_item", "timestamp": "1970-01-01T00:00:20Z", "payload": {
                "type": "message", "role": "assistant", "phase": "final_answer",
                "content": [{"type": "output_text", "text": "done"}]}},
            {"type": "event_msg", "timestamp": "1970-01-01T00:00:21Z", "payload": {
                "type": "task_complete", "last_agent_message": "done"}},
        ]
        loop.write(rollout, "".join(json.dumps(record) + "\n" for record in records))
    if thread_present:
        loop.write(session_dir / ".thread.json", json.dumps({"thread_id": "thread-a", "rollout": str(rollout)}))
    claude = tmp_path / "sid-a.jsonl"
    answer = {"type": "assistant", "timestamp": "1970-01-01T00:00:20Z", "message": {"model": "model"}}
    end = {"type": "system", "subtype": "turn_duration", "timestamp": "1970-01-01T00:00:21Z"}
    loop.write(claude, json.dumps(answer) + "\n" + json.dumps(end) + "\n")
    rec = {"harness": harness, "session_dir": str(session_dir), "sid": "sid-a", "transcript": str(claude)}
    if refresh == "prompt":
        rec.update(awaiting_turn=True, delivered_at=19.5)
    elif refresh:
        rec.update(refresh_mids=[1], last_mids=[1], awaiting_turn=True, compacting=True,
                   delivered_at=20.5 if refresh is True else refresh)

    from dan.scheduler.answered_since import answered_since

    assert rt.between_turns("a", rec, loop.clock.now()) is ended
    assert rec.get("awaiting_turn", False) is awaiting
    assert answered_since(rt.files, rt.transcript(rec), 20.0) is answered
    assert answered_since(rt.files, rt.transcript(rec), 20.5) is False
    if refresh == "prompt":
        assert "enqueue and typed prompt checks" in rec["codex_off"]
    if harness == "codex" and thread_present:
        assert calls and all(str(path) == str(rollout) and tail == 400_000 for path, tail in calls)
    else:
        assert calls == []


def test_between_turns_recovers_after_untimed_codex_turn(tmp_path):
    rt = make_runtime(FakeTeam(tmp_path, ["a"]), log=[].append)
    session = tmp_path / "session"
    rollout = tmp_path / "rollout.jsonl"
    loop.write(session / ".thread.json", json.dumps({"thread_id": "thread-a", "rollout": str(rollout)}))
    records = [
        {"type": "response_item", "timestamp": "1970-01-01T00:00:20Z", "payload": {
            "type": "message", "role": "assistant", "phase": "final_answer",
            "content": [{"type": "output_text", "text": "done"}]}},
        {"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": "done"}},
    ]
    loop.write(rollout, "".join(json.dumps(record) + "\n" for record in records))
    rec = {"harness": "codex", "session_dir": str(session), "sid": "sid-a"}

    assert rt.between_turns("a", rec, loop.clock.now()) is False
    assert "turn-end tracking" in rec["codex_off"]
    records.append({"type": "event_msg", "timestamp": "1970-01-01T00:00:22Z", "payload": {
        "type": "task_complete", "last_agent_message": "done"}})
    loop.write(rollout, "".join(json.dumps(record) + "\n" for record in records))
    assert rt.between_turns("a", rec, loop.clock.now()) is True
    assert "turn-end tracking" not in rec.get("codex_off", [])


def test_between_turns_releases_aborted_codex_turn(tmp_path):
    from dan.scheduler.answered_since import answered_since

    rt = make_runtime(FakeTeam(tmp_path, ["a"]), log=[].append)
    session = tmp_path / "session"
    rollout = tmp_path / "rollout.jsonl"
    loop.write(session / ".thread.json", json.dumps({"thread_id": "thread-a", "rollout": str(rollout)}))
    records = [
        {"type": "response_item", "timestamp": "1970-01-01T00:00:20Z", "payload": {
            "type": "message", "role": "assistant", "phase": "final_answer",
            "content": [{"type": "output_text", "text": "done"}]}},
        {"type": "event_msg", "timestamp": "1970-01-01T00:00:21Z", "payload": {"type": "turn_aborted"}},
    ]
    loop.write(rollout, "".join(json.dumps(record) + "\n" for record in records))
    rec = {"harness": "codex", "session_dir": str(session), "sid": "sid-a"}

    assert rt.between_turns("a", rec, loop.clock.now()) is True
    assert answered_since(rt.files, rt.transcript(rec), 20.0) is False
    assert "turn-end tracking" not in rec.get("codex_off", [])
