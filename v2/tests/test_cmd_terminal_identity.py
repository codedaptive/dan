# codechi:test zit
from dataclasses import replace
from types import SimpleNamespace

import pytest
from dan.cli.cmd_down import cmd_down
from dan.cli.cmd_halt import cmd_halt
from dan.cli.cmd_sleep import cmd_sleep
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.runtime import Runtime
from dan.testing.scheduler_put_seat import put_seat
from dan.team.team import Team
from dan.testing import scheduler as loop
from dan.testing.team import team_inputs

from loop_support import SCREEN_EMPTY, Clock, ExitDialogPane, FakeHerdr, make_runtime


@pytest.fixture(params=[
    pytest.param("own", id="own"),
    pytest.param("other-seat", id="other-seat"),
    pytest.param("other-team", id="other-team"),
    pytest.param("other-seat-finished", id="other-seat-finished"),
    pytest.param("gone", id="gone"),
])
def identity_case(request, halt_teams):
    setup = halt_teams("source-and-ledger", False)
    team = setup.teams[0]
    first, second = team.sessions()[:2]
    sent, output, logs = [], [], []
    clock = Clock()
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    rt = Runtime(team, replace(setup.rt.ports, clock=clock, open_terminals=lambda _: terminals), log=logs.append)
    rt.herdr = FakeHerdr({first.agent: "working", second.agent: "working"})
    address = put_seat(rt, first, "first")
    other = put_seat(rt, second, "second")
    for target in (address, other):
        terminals.report(target, "idle")
        terminals.write(target, SCREEN_EMPTY)
    case = request.param
    if case in ("other-seat", "other-team", "other-seat-finished"):
        labels = {"dan.team": "other-team"} if case == "other-team" else {"dan.seat": "someone-else"}
        terminals.label(address, labels)
        terminals.set_screen(address, ExitDialogPane(1, "unchanged").screen())
    if case == "other-seat-finished":
        terminals.exit(address, 0)
    if case == "gone":
        address = "t99"
        state = team.load_state()
        state[first.key]["address"] = address
        team.save_state(state)
    ports = replace(setup.commands, clock=clock, out=output.append)
    return SimpleNamespace(case=case, team=team, first=first, second=second, address=address, other=other,
                           rt=rt, terminals=terminals, ports=ports, sent=sent, output=output, logs=logs)


def test_stop_terminal_identity(identity_case):
    c = identity_case
    stopped = c.rt.stop(c.first, c.team.load_state())
    assert stopped is (c.case == "own")
    assert [text for address, text in c.sent if address == c.address] == (["/exit\r"] if c.case == "own" else [])
    assert any(c.first.display in line and "unknown owner" in line for line in c.logs) is (
        c.case in ("other-seat", "other-team"))


def test_cmd_down_terminal_identity(identity_case):
    c = identity_case
    cmd_down(c.ports, c.team, c.rt, SimpleNamespace(close=False))
    assert [text for address, text in c.sent if address == c.other] == ["/exit\r"]
    assert [text for address, text in c.sent if address == c.address] == (["/exit\r"] if c.case == "own" else [])
    assert any(c.first.display in line and "unknown owner" in line for line in c.output) is (
        c.case in ("other-seat", "other-team"))


def test_cmd_sleep_terminal_identity(identity_case):
    c = identity_case
    cmd_sleep(c.ports, c.team, c.rt, SimpleNamespace(name=c.first.key, force=False))
    assert [text for address, text in c.sent if address == c.address] == (["/exit\r"] if c.case == "own" else [])
    if c.case != "own":
        assert any(c.first.display in line and "unknown owner" in line for line in c.output) is (
            c.case in ("other-seat", "other-team"))
        assert any(c.first.display in line and "not running" in line for line in c.output) is (
            c.case in ("gone", "other-seat-finished"))


@pytest.mark.parametrize("identity_case", [
    pytest.param("own", id="own"),
    pytest.param("other-seat", id="other-seat"),
    pytest.param("other-team", id="other-team"),
    pytest.param("other-seat-finished", id="other-seat-finished"),
    pytest.param("gone", id="gone"),
    pytest.param("other-seat-during-wait", id="other-seat-during-wait"),
    pytest.param("other-team-during-wait", id="other-team-during-wait"),
    pytest.param("gone-during-wait", id="gone-during-wait"),
], indirect=True)
def test_cmd_halt_terminal_identity(identity_case, monkeypatch):
    c = identity_case
    c.terminals.report(c.other, "working")
    before = c.terminals.get(c.address) if c.case != "gone" else None
    killed, interrupted, transition = [], [], []
    kill, interrupt = c.terminals.kill, c.terminals.interrupt
    sleep = c.ports.clock.sleep
    sleeps = []

    def record_kill(address, machine=None):
        killed.append(address)
        return kill(address, machine)

    def record_interrupt(address, machine=None):
        interrupted.append(address)
        return interrupt(address, machine)

    def wait_and_change(seconds):
        sleeps.append(seconds)
        if len(sleeps) == 2 and c.case.endswith("-during-wait"):
            if c.case == "gone-during-wait":
                c.terminals.exit(c.address, 0)
                c.terminals.rm(c.address)
            else:
                labels = ({"dan.seat": "someone-else"} if c.case == "other-seat-during-wait"
                          else {"dan.team": "other-team"})
                c.terminals.label(c.address, labels)
            transition.append((len(c.sent), len(killed), len(interrupted)))
        sleep(seconds)

    monkeypatch.setattr(c.terminals, "kill", record_kill)
    monkeypatch.setattr(c.terminals, "interrupt", record_interrupt)
    monkeypatch.setattr(c.ports.clock, "sleep", wait_and_change)
    exit_code = None
    try:
        cmd_halt(c.ports, c.team, c.rt, SimpleNamespace(reason="test", wait=6, grace=0))
    except SystemExit as error:
        exit_code = error.code
    if c.case.endswith("-during-wait"):
        assert len(transition) == 1
    unknown = [line for line in c.output if c.first.display in line and "unknown owner" in line]
    quiet = c.case in ("own", "gone", "other-seat-finished", "gone-during-wait")
    assert len(unknown) == (0 if quiet else 1)
    assert exit_code in ((None, 0) if quiet else (1,))
    assert (c.other, "/exit\r") in c.sent
    assert c.other in killed
    assert c.terminals.get(c.other).state == "finished"
    assert c.terminals.get(c.other).reason == "killed"
    assert c.team.load_state()[c.second.key]["stop_reason"] == "killed"
    if c.case == "own":
        assert (c.address, "/exit\r") in c.sent
        assert c.address in killed
        assert any("every session has exited" in line for line in c.output)
    elif c.case.endswith("-during-wait"):
        assert (c.address, "/exit\r") in c.sent
        sent_at, killed_at, interrupted_at = transition[0]
        assert not any(address == c.address for address, _ in c.sent[sent_at:])
        assert c.address not in killed[killed_at:] and c.address not in interrupted[interrupted_at:]
        if c.case == "gone-during-wait":
            assert any("every session has exited" in line for line in c.output)
        else:
            assert c.terminals.get(c.address).state == "live"
    else:
        assert not any(address == c.address for address, _ in c.sent)
        assert c.address not in interrupted and c.address not in killed
        if before is not None:
            assert c.terminals.get(c.address) == before


@pytest.mark.parametrize("action", [pytest.param("start", id="start"), pytest.param("restart", id="restart")])
def test_restart_mark_cleared(tmp_path, monkeypatch, action):
    now = 1_800_000_000.0
    team = Team(*team_inputs(tmp_path, product="fake", lanes=["alpha"],
                             cfg=dict(idle_exit_h=0, patrol_min=0, mirror_min=0, gather_s=10**10, warm_s=0),
                             env={"HOME": str(tmp_path)}))
    team.disk_check_s = 0
    team.ports.files.write_text(team.settings.claude_json, "{}")
    team.save_state({"alpha": {"restart_pending": True, "restart_marked_at": now - 120,
                               "status": "idle", "state_since": now - 120}})
    monkeypatch.setattr(loop.clock, "now", lambda: now)
    rt = make_runtime(team, herdr=FakeHerdr({}), store=loop.FakeMailStore(loop.clock))
    loop.capture_job(rt.ports.proc, "/bin/sh", [])
    seat = team.session("alpha")
    if action == "start":
        assert rt.start(seat, team.load_state())
    else:
        address = put_seat(rt, seat, "alpha")
        rt.terminals.report(address, "idle")
        sent = []
        rt.terminals.set_input(lambda *item: sent.append(item))
        rt.tick()
        assert sent == [(address, "/exit\r")]
    assert team.load_state()["alpha"].get("restart_marked_at") is None
