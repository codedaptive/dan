# codechi:test zit
from contextlib import closing

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.mailstore import SqliteMailStore
from dan.model.scheduler import START_GRACE_S
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.scheduler_panes import FakeHerdr
from loop_support import _jsonl, make_runtime


@pytest.mark.parametrize("case", [
    pytest.param("empty", id="turn-without-answer"),
    pytest.param("synthetic", id="turn-with-synthetic-error"),
    pytest.param("later-error", id="answered-then-api-error"),
    pytest.param("blocked", id="blocked-then-gone"),
    pytest.param("retry", id="redelivered-once"),
    pytest.param("answered", id="answered"),
    pytest.param("late-answer", id="answer-visible-next-tick"),
    pytest.param("old", id="old-answer-only"),
])
def test_startup_mail_settles_after_first_turn(tmp_path, team_inputs, case):
    team = Team(*team_inputs(tmp_path, lanes=["a"], env={"HOME": str(tmp_path)}))
    seat = team.session("a")
    with closing(SqliteMailStore(tmp_path / "messages.db", files=LocalFiles(), clock=loop.clock)) as store:
        rt = make_runtime(team, log=[].append, herdr=FakeHerdr({}), store=store)
        loop.write(team.dir / "down", "down")
        mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "first prompt work")
        if case == "old":
            sid = "old-session"
            team.save_state({"a": {"sid": sid}})
            target = team.ports.seats.launch_target(team.team_json(), "a", sid)
            team.ports.files.ensure_folder(target.transcript.parent)
            team.ports.files.write_text(target.transcript, "")
            _jsonl(tmp_path / "home/.claude/projects/project" / f"{sid}.jsonl", [{
                "type": "assistant", "timestamp": loop.utc_stamp(loop.clock.now() - 1),
                "message": {"model": "model", "content": "earlier answer"},
            }])
        assert rt.start(seat, team.load_state(), resume=case == "old")
        rec = team.load_state()["a"]
        address = rec["address"]
        assert (store.get(mid)["state"], store.get(mid)["attempts"], rec["startup_mids"]) == (
            "delivered", 1, [mid])
        assert "first prompt work" in team.ports.files.read_text(team.dir / "launch/a.sh")
        if case == "old":
            assert rec["sid"] == "old-session"
        rt.tick()

        if case in ("blocked", "retry"):
            rt.terminals.report(address, "blocked")
            rt.tick()
            assert store.get(mid)["state"] == "delivered"
            rt.terminals.exit(address, 1)
            loop.clock.wall_ns += (START_GRACE_S + 1) * 1_000_000_000
            rt.tick()
            assert store.get(mid)["state"] == "queued"
            assert team.load_state()["a"]["startup_mids"] == []
            if case == "blocked":
                return
            assert rt.start(seat, team.load_state())
            rec = team.load_state()["a"]
            address = rec["address"]
            assert (store.get(mid)["state"], store.get(mid)["attempts"], rec["startup_mids"]) == (
                "delivered", 2, [mid])
            assert "first prompt work" in team.ports.files.read_text(team.dir / "launch/a.sh")

        if case in ("synthetic", "later-error", "answered", "retry"):
            row = {"type": "assistant", "timestamp": loop.utc_stamp(rec["starting_at"] + 1),
                   "message": {"model": "<synthetic>" if case == "synthetic" else "model",
                               "content": "answer"}}
            if case == "synthetic":
                row["isApiErrorMessage"] = True
            rows = [row]
            if case == "later-error":
                rows.append({"type": "assistant", "timestamp": loop.utc_stamp(rec["starting_at"] + 2),
                             "message": {"model": "<synthetic>", "content": "error"},
                             "isApiErrorMessage": True})
            _jsonl(tmp_path / "home/.claude/projects/project" / f"{rec['sid']}.jsonl", rows)
        rt.terminals.report(address, "working")
        rt.terminals.report(address, "idle")
        rt.tick()
        assert store.get(mid)["state"] == "delivered"
        if case in ("empty", "synthetic", "old", "late-answer"):
            assert team.load_state()["a"]["startup_mids"] == [mid]
        if case == "late-answer":
            _jsonl(tmp_path / "home/.claude/projects/project" / f"{rec['sid']}.jsonl", [{
                "type": "assistant", "timestamp": loop.utc_stamp(rec["starting_at"] + 1),
                "message": {"model": "model", "content": "answer"},
            }])
        rt.tick()
        answered = case in ("answered", "later-error", "late-answer", "retry")
        assert store.get(mid)["state"] == ("delivered" if answered else "queued")
        assert team.load_state()["a"]["startup_mids"] == []
        if answered:
            rt.terminals.exit(address, 0)
            loop.clock.wall_ns += (START_GRACE_S + 1) * 1_000_000_000
            rt.tick()
            assert (store.get(mid)["state"], store.get(mid)["attempts"]) == (
                "delivered", 2 if case == "retry" else 1)
