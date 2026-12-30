# codechi:test rit
"""A context warning or compact-now takes the next turn ahead of mail."""
import json
from types import SimpleNamespace

import pytest

from dan.fakes.mailstore import FakeMailStore
from dan.testing import scheduler as loop
from dan.scheduler.queue_refresh import queue_compaction
from dan.testing.scheduler import COMPACT, utc_stamp
from dan.testing.scheduler_panes import FakeHerdr, owned
from dan.testing.scheduler_team import FakeTeam

from loop_support import make_runtime

@pytest.fixture
def seat(tmp_path):
    team = FakeTeam(tmp_path, ["a"])
    team.team_json = lambda: {"lanes": {}}
    team.ports.seats.launch_target = lambda _team, key: SimpleNamespace(session_dir=tmp_path / "seats" / key)
    loop.write(tmp_path / "seats/a/ledger/reports/handoff.md", "previous handoff")
    pane = FakeHerdr({"a": "working"})
    pane.screen = "❯ "
    pane.births["a"] = loop.clock.now() - 3600
    path = tmp_path / "a.jsonl"
    loop.write(path, "")
    rec = {"sid": "a", "status": "working", "starting_at": pane.births["a"], "first_turn_seen": True,
           "transcript": str(path), "bg_until": loop.clock.now() + 600}
    team.state = {"a": rec}
    owned(pane, team.state, "a")
    store = FakeMailStore(loop.clock)
    rt = make_runtime(team, herdr=pane, store=store)
    return SimpleNamespace(team=team, rt=rt, pane=pane, store=store, path=path, rec=rec)


def record(seat, kind, **fields):
    loop.clock.sleep(3)
    row = {"type": kind, "timestamp": utc_stamp(loop.clock.now()), **fields}
    loop.files.append(seat.path, json.dumps(row) + "\n")


def warning(seat, kind="lane", sid="a"):
    root = seat.team.dir
    seat.team.session("a").kind = kind
    launch = f"export CODETEAM_HOME={root}\nexport CODETEAM_MANIFEST=/teams/sample.toml\n"
    if kind == "lane":
        launch += f"export CODETEAM_SWT='{root}/work crew/repo'\n"
        path = root / "work crew/ledger/ctx-state.json"
    else:
        path = root / "run/ctx/sample-a.json"
    loop.write(root / "launch/a.sh", launch + "export CODETEAM_CTX_WINDOW=520000\n")
    loop.write(path, json.dumps({"session": sid, "prompted": loop.clock.now(), "at": 364_000}))


@pytest.mark.parametrize("source", ["lane", "staff", "compact-now"])
def test_tick_refresh_before_mail(seat, source):
    mail = seat.store.add("general", "Orc", "NOTE", "Coord-a", "a", "waiting")
    record(seat, "assistant", message={"usage": {"input_tokens": 90_000}, "content": [
        {"type": "tool_use", "name": "Agent", "id": "lead", "input": {"run_in_background": True}}]})
    if source == "compact-now":
        seat.team.idle_mode = "clear"
        seat.rec["idle_clear"] = {"key": "seat/fake/a/handoff", "at": loop.clock.now()}
        seat.rec.update(queue_compaction(seat.store, seat.team.session("a"), loop.clock.now()))
        loop.clock.sleep(1)
        warning(seat)
    else:
        warning(seat, source)
    seat.rt.tick()
    assert seat.pane.prompts == []
    record(seat, "system", subtype="stop_hook_summary")
    seat.rt.tick()
    assert seat.pane.prompts == [("a", COMPACT[2])]
    assert seat.store.get(mail)["state"] == "queued"
    later = seat.store.add("general", "Orc", "NOTE", "Coord-a", "a", "more mail")
    loop.clock.sleep(60)
    seat.rt.tick()
    assert seat.pane.prompts == [("a", COMPACT[2])]
    record(seat, "user", message={"content": "<command-name>/compact</command-name>"})
    seat.rt.tick()
    assert len(seat.pane.prompts) == 2
    assert seat.pane.prompts[1][0] == "a"
    resume = seat.pane.prompts[1][1]
    handoff = seat.team.dir / "seats/a/ledger/reports/handoff.md"
    assert f"earlier handoff is {handoff}" in resume
    assert f"next handoff to {handoff}" in resume
    assert ".claude/commands/recover-from-compact.md" in resume
    record(seat, "user", message={"content": resume})
    record(seat, "system", subtype="turn_duration", isSidechain=True)
    seat.rt.tick()
    assert [seat.store.get(mid)["state"] for mid in (mail, later)] == ["queued", "queued"]
    record(seat, "system", subtype="turn_duration")
    seat.rt.tick()
    assert [seat.store.get(mid)["state"] for mid in (mail, later)] == ["delivered", "delivered"]
    assert len(seat.pane.prompts) == 3
    assert "refresh_mids" not in seat.rec


@pytest.mark.parametrize("ctx,expected", [(139_999, False), (140_000, True)])
def test_threshold_without_warning(seat, ctx, expected):
    seat.team.idle_exit_min = 1
    seat.pane.status["a"] = seat.rec["status"] = "idle"
    seat.rec["state_since"] = loop.clock.now() - 120
    seat.rec.pop("bg_until")
    record(seat, "assistant", message={"usage": {"input_tokens": ctx}})
    record(seat, "system", subtype="turn_duration")
    acts, _ = seat.rt.tick()
    if expected:
        assert seat.pane.prompts == [("a", COMPACT[2])]
        assert not any(act[0] == "stop" for act in acts)
    else:
        assert not seat.store.pending("a")
        assert ("a", COMPACT[2]) not in seat.pane.prompts


@pytest.mark.parametrize("guard", ["held", "skip", "old-session", "already-handled", "no-end"])
def test_refresh_guards(seat, guard):
    warning(seat, sid="previous" if guard in ("old-session", "skip") else "a")
    if guard == "held":
        seat.team.holds = {"a"}
    elif guard == "skip":
        seat.team.cfg["refresh_skip"] = ["a"]
        record(seat, "assistant", message={"usage": {"input_tokens": 370_000}})
    elif guard == "already-handled":
        seat.rec["refreshed_at"] = loop.clock.now()
    if guard != "no-end":
        record(seat, "system", subtype="turn_duration")
    seat.rt.tick()
    assert seat.store.pending("a", held=True) == []
    assert seat.pane.prompts == []


def test_warned_seat_needs_no_mail_or_idle_refresh(seat):
    seat.team.idle_mode = "clear"
    seat.team.cfg.update(refresh_idle_min=0, deliver_between_turns=False)
    warning(seat)
    record(seat, "system", subtype="turn_duration")
    seat.rt.tick()
    assert seat.pane.prompts == [("a", COMPACT[2])]


def test_lead_turn_and_stale_ready_cannot_release_compaction(seat):
    warning(seat)
    record(seat, "assistant", message={"content": "still working"})
    record(seat, "system", subtype="turn_duration", isSidechain=True)
    seat.rt.tick()
    seat.pane.status["a"] = "idle"
    seat.rt.tick()
    assert seat.pane.prompts == []
    record(seat, "system", subtype="turn_duration")
    seat.rt.tick()
    assert seat.pane.prompts == [("a", COMPACT[2])]
    seat.pane.status["a"] = "working"
    seat.pane.seqs["a"] = 2
    seat.rt.tick()
    assert seat.pane.prompts == [("a", COMPACT[2])]
    record(seat, "user", message={"content": "<local-command-stdout>Compacted</local-command-stdout>"})
    seat.rt.tick()
    assert seat.pane.prompts[-1][0] == "a"
    assert str(seat.team.dir / "seats/a/ledger/reports/handoff.md") in seat.pane.prompts[-1][1]


def test_start_keeps_mail_behind_queued_compaction(seat):
    mail = seat.store.add("general", "Orc", "NOTE", "Coord-a", "a", "waiting")
    seat.rec.update(queue_compaction(seat.store, seat.team.session("a"), loop.clock.now()))
    assert seat.rt.start(seat.team.session("a"), seat.team.state)
    assert seat.team.launched == ("a", None)
    assert seat.store.get(mail)["state"] == "queued"
