# codechi:test rit
"""A context warning or compact-now takes the next turn ahead of mail."""
import json
import re
from types import SimpleNamespace

import pytest

from dan.fakes.mailstore import FakeMailStore
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.constants import RESUME_LINE
from dan.scheduler.queue_refresh import queue_compaction
from dan.scheduler.refresh_in_progress import refresh_in_progress
from dan.testing import scheduler as loop
from dan.testing.scheduler import COMPACT, utc_stamp
from dan.testing.scheduler_put_seat import put_seat
from dan.testing.scheduler_team import FakeTeam

from loop_support import DiskTeam, make_runtime

RESUME_SKILL = "team/claude/skills/seat-resume/SKILL.md"


@pytest.fixture
def seat(tmp_path):
    team = FakeTeam(tmp_path, ["a"])
    sent = []

    def on_input(address, text):
        sent.append((address, text))
        if terminals.get(address).status.state != "working":
            terminals.report(address, "working")

    terminals = FakeTerminals(on_input=on_input)
    path = tmp_path / "a.jsonl"
    loop.write(path, "")
    rec = {"sid": "a", "status": "working", "starting_at": loop.clock.now() - 3600, "first_turn_seen": True,
           "transcript": str(path), "bg_until": loop.clock.now() + 600}
    team.state = {"a": rec}
    store = FakeMailStore(loop.clock)
    rt = make_runtime(team, terminals=terminals, store=store)
    address = put_seat(rt, team.session("a"), "a")
    terminals.report(address, "working")
    return SimpleNamespace(team=team, rt=rt, sent=sent, store=store, path=path, rec=rec, address=address)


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
        seat.rec["idle_clear"] = {"at": loop.clock.now()}
        seat.rec.update(queue_compaction(seat.store, seat.team.session("a"), loop.clock.now()))
        loop.clock.sleep(1)
        warning(seat)
    else:
        warning(seat, source)
    seat.rt.tick()
    assert seat.sent == []
    record(seat, "system", subtype="stop_hook_summary")
    seat.rt.tick()
    assert seat.sent == [(seat.address, COMPACT[2] + "\r")]
    assert seat.store.get(mail)["state"] == "queued"
    later = seat.store.add("general", "Orc", "NOTE", "Coord-a", "a", "more mail")
    loop.clock.sleep(60)
    seat.rt.tick()
    assert seat.sent == [(seat.address, COMPACT[2] + "\r")]
    record(seat, "user", message={"content": "<command-name>/compact</command-name>"})
    seat.rt.tick()
    assert len(seat.sent) == 2
    assert seat.sent[0] == (seat.address, COMPACT[2] + "\r")
    address, resume = seat.sent[1]
    assert address == seat.address
    assert re.fullmatch(re.escape(RESUME_LINE) + r" \[delivery [^\s\[\]]+\]\r", resume)
    record(seat, "user", message={"content": resume.removesuffix("\r")})
    record(seat, "system", subtype="turn_duration", isSidechain=True)
    seat.rt.tick()
    assert [seat.store.get(mid)["state"] for mid in (mail, later)] == ["queued", "queued"]
    record(seat, "system", subtype="turn_duration")
    seat.rt.tick()
    assert [seat.store.get(mid)["state"] for mid in (mail, later)] == ["queued", "queued"]
    assert len(seat.sent) == 2
    assert seat.rec.get("refresh_mids")


@pytest.mark.parametrize("ctx,expected", [(139_999, False), (140_000, True)])
def test_threshold_without_warning(seat, ctx, expected):
    seat.team.idle_exit_min = 1
    seat.rec["status"] = "idle"
    seat.rt.terminals.report(seat.address, "idle")
    seat.rec["state_since"] = loop.clock.now() - 120
    seat.rec.pop("bg_until")
    record(seat, "assistant", message={"usage": {"input_tokens": ctx}})
    record(seat, "system", subtype="turn_duration")
    acts, _ = seat.rt.tick()
    if expected:
        assert seat.sent == [(seat.address, COMPACT[2] + "\r")]
        assert not any(act[0] == "stop" for act in acts)
    else:
        assert not seat.store.pending("a")
        assert (seat.address, COMPACT[2] + "\r") not in seat.sent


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
    assert seat.sent == []


def test_warned_seat_needs_no_mail_or_idle_refresh(seat):
    seat.team.idle_mode = "clear"
    seat.team.cfg.update(refresh_idle_min=0, deliver_between_turns=False)
    warning(seat)
    record(seat, "system", subtype="turn_duration")
    seat.rt.tick()
    assert seat.sent == [(seat.address, COMPACT[2] + "\r")]


def test_lead_turn_and_stale_ready_cannot_release_compaction(seat):
    warning(seat)
    record(seat, "assistant", message={"content": "still working"})
    record(seat, "system", subtype="turn_duration", isSidechain=True)
    seat.rt.tick()
    seat.rt.terminals.report(seat.address, "idle")
    seat.rt.tick()
    assert seat.sent == []
    record(seat, "system", subtype="turn_duration")
    seat.rt.tick()
    assert seat.sent == [(seat.address, COMPACT[2] + "\r")]
    seat.rt.terminals.report(seat.address, "working")
    seat.rt.tick()
    assert seat.sent == [(seat.address, COMPACT[2] + "\r")]
    record(seat, "user", message={"content": "<local-command-stdout>Compacted</local-command-stdout>"})
    seat.rt.tick()
    assert seat.sent[-1][0] == seat.address
    assert RESUME_SKILL in seat.sent[-1][1]
    assert seat.sent[-1][1].endswith("\r")


def test_slash_last_refresh_outlasts_a_turn_end_in_its_own_second(seat):
    loop.clock.sleep(0.3)
    record(seat, "system", subtype="turn_duration")
    loop.clock.sleep(0.5)
    mid = seat.store.add("runtime", "codeteam", "RUNTIME", "Coord-a", "a", COMPACT[3])
    seat.rec["refresh_mids"] = [mid]
    seat.rt.deliver(seat.team.session("a"), mid, seat.team.state)
    assert seat.sent == [(seat.address, "/recover-from-compact\r")]
    assert refresh_in_progress(seat.rt, seat.rec) is True
    record(seat, "system", subtype="turn_duration")
    assert refresh_in_progress(seat.rt, seat.rec) is False


def test_compact_that_starts_no_turn_holds_the_seat_for_its_grace(seat):
    seat.rt.terminals.set_input(lambda *sent: seat.sent.append(sent))
    record(seat, "system", subtype="turn_duration")
    seat.rt.terminals.report(seat.address, "idle")
    seat.rec.update(queue_compaction(seat.store, seat.team.session("a"), loop.clock.now()))
    mail = seat.store.add("general", "Orc", "NOTE", "Coord-a", "a", "waiting")
    compact, resume = seat.rec["refresh_mids"]
    seat.rt.tick()
    assert seat.sent == [(seat.address, COMPACT[2] + "\r")]
    loop.clock.sleep(599)
    seat.rt.tick()
    assert seat.sent == [(seat.address, COMPACT[2] + "\r")]
    assert [seat.store.get(mid)["state"] for mid in (compact, resume, mail)] == ["delivered", "queued", "queued"]
    loop.clock.sleep(1)
    seat.rt.tick()
    assert len(seat.sent) == 2
    assert seat.sent[0] == (seat.address, COMPACT[2] + "\r")
    assert seat.sent[1][0] == seat.address
    assert RESUME_SKILL in seat.sent[1][1]
    assert seat.sent[1][1].endswith("\r")


def test_start_keeps_mail_behind_queued_compaction(tmp_path):
    team = DiskTeam(tmp_path, ["a"])
    session = team.session("a")
    session.kind = "staff"
    store = FakeMailStore(loop.clock)
    rt = make_runtime(team, store=store)
    mail = store.add("general", "Orc", "NOTE", "Coord-a", "a", "waiting")
    team.save_state({"a": queue_compaction(store, session, loop.clock.now())})
    assert rt.start(session, team.load_state())
    assert team.launched == ("a", None)
    assert store.get(mail)["state"] == "queued"
