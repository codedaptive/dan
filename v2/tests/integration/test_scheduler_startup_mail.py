# codechi:test zit
from contextlib import closing
from dataclasses import replace

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.mailstore import SqliteMailStore
from dan.model.scheduler import START_GRACE_S
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat
from loop_support import FakeTeam, _jsonl, make_runtime


def test_tick_raw_turn_does_not_complete_startup_recovery(tmp_path):
    team = FakeTeam(tmp_path, ["a"])
    logs = []
    rt = make_runtime(team, log=logs.append)
    address = put_seat(rt, team.session("a"), "a")
    started = rt.clock.now() - 1000
    team.state["a"].update(starting_at=started, started_at=started, start_id="start-a", turn=0, turn_of=address,
                           recovery_pending=True, first_turn_seen=False, status="working")
    mid = rt.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "work")
    rt.seat_events()
    rt.terminals.report(address, "working")
    rt.terminals.report(address, "done")

    rt.tick()
    rec = team.load_state()["a"]
    assert rec["turn"] == 1
    assert rec["recovery_pending"] is True
    assert rec["no_turn"]["recovery"] == ["startup"]
    assert rt.store.get(mid)["state"] == "queued"
    assert len([line for line in logs if line.startswith("fault: a:")]) == 1

    rt.tick()
    assert team.load_state()["a"]["recovery_pending"] is True
    assert rt.store.get(mid)["state"] == "queued"
    assert len([line for line in logs if line.startswith("fault: a:")]) == 1


@pytest.mark.parametrize("case", [
    pytest.param("empty", id="turn-without-answer"),
    pytest.param("synthetic", id="turn-with-synthetic-error"),
    pytest.param("later-error", id="answered-then-api-error"),
    pytest.param("blocked", id="blocked-then-gone"),
    pytest.param("retry", id="redelivered-once"),
    pytest.param("answered", id="answered"),
    pytest.param("late-answer", id="answer-visible-next-tick"),
    pytest.param("old", id="old-answer-only"),
    pytest.param("prior-failure", id="new-start-clears-failure"),
])
def test_startup_mail_settles_after_first_turn(tmp_path, team_inputs, case):
    team = Team(*team_inputs(tmp_path, lanes=["a"], env={"HOME": str(tmp_path)}))
    seat = team.session("a") if case == "prior-failure" else replace(team.session("a"), kind="transient")
    with closing(SqliteMailStore(tmp_path / "messages.db", files=LocalFiles(), clock=loop.clock)) as store:
        rt = make_runtime(team, log=[].append, herdr=FakeHerdr({}), store=store)
        loop.write(team.dir / "down", "down")
        if case == "prior-failure":
            episode = {"seq": 7, "prompt": None, "since": 123, "ordinary": True, "recovery": ["codex-binding"]}
            team.save_state({"a": {"start_id": "old-start", "starting_at": loop.clock.now() - START_GRACE_S - 1,
                                   "recovery_failed": "api_error", "no_turn": episode}})
            mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "held work")
            store.mark(mid, "held", "unrelated hold")
            held = store.get(mid)
            state = team.load_state()
            assert rt.start(seat, state)
            durable = team.load_state()["a"]
            assert durable["start_id"] and durable["start_id"] != "old-start"
            assert state["a"]["start_id"] == durable["start_id"]
            assert "recovery_failed" not in durable and "recovery_failed" not in state["a"]
            assert durable["no_turn"] == episode and state["a"]["no_turn"] == episode
            assert store.get(mid) == held
            return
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
