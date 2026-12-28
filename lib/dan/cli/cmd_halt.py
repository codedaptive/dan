import copy
import datetime as dt

from dan.model.errors import TerminalError
from dan.paths.zone_clean_argv import zone_clean_argv
from dan.scheduler.answer_exit_dialog import answer_exit_dialog
from dan.scheduler.end_turn import end_turn
from dan.scheduler.live_at import live_at
from dan.scheduler.own_terminal import own_terminal
from dan.scheduler.record_kill import record_kill
from dan.scheduler.recorded_address import recorded_address
from dan.scheduler.seat_status import seat_status
from dan.scheduler.terminal_at import terminal_at
from dan.scheduler.unknown_owner_lines import unknown_owner_lines
from dan.team.constants import CT_HOME
from dan.team.own_work_tree import own_work_tree

from .cmd_down import cmd_down

_KILL_WAIT_S = 15


def cmd_halt(ports, team, rt, a) -> None:
    """Keep the team down, interrupt working seats after --grace and kill remaining seats after --wait. Only a seat's
    own terminal is typed into, interrupted or killed. An unknown owner at a recorded address is left alone, and halt
    exits 1 while one remains."""
    from types import SimpleNamespace
    halted = team.home / "HALTED"
    ports.files.write_text(halted, a.reason or f"Halted by Bob {dt.datetime.fromtimestamp(ports.clock.now()):%Y-%m-%d %H:%M} (codeteam2 halt). "
                      "Remove this file, or run codeteam2 unhalt, to let the team start again.\n")
    ports.out(f"{team.product}: HALTED ({halted})")
    reported = cmd_down(ports, team, rt, SimpleNamespace(close=False))
    survivors = _wait_then_kill(ports, team, rt, a)
    unknown = _unknown_at_end(team, rt.terminals, reported)
    if survivors:
        ports.out(f"{team.product}: not ended after the kill: " + ", ".join(s.display for s, _, _ in survivors))
    for line in unknown:
        if line not in reported:
            ports.out(line)
    if not survivors and not unknown:
        ports.out(f"{team.product}: every session has exited")
    _clean_build_output(ports, team)
    if survivors or unknown:
        raise SystemExit(1)


def _wait_then_kill(ports, team, rt, a):
    """Wait for the seats' own terminals to end. The seats still live after the kill at --wait."""
    start, nudged = ports.clock.now(), set()
    while left := _running(team, rt.terminals):
        if ports.clock.now() - start > a.wait:
            return _kill_remaining(ports, team, rt.terminals, left, a.wait)
        for s, address, status in left:
            try:
                text = rt.terminals.read(address, lines=20)
            except TerminalError:
                text = ""
            if rt.ports.screen.exit_dialog(text):
                _answer_dialog(ports, rt, s, address)
            elif status == "working" and ports.clock.now() - start > a.grace and s.key not in nudged:
                nudged.add(s.key)
                end_turn(ports.out, rt.terminals, s, address)
        ports.clock.sleep(5)
    return []


def _answer_dialog(ports, rt, s, address):
    try:
        key = answer_exit_dialog(rt.terminals, rt.ports.screen, address, "1. Exit and stop tasks")
    except TerminalError:
        return
    if key == "enter":
        ports.out(f"{s.display}: background work stopped, exiting")


def _kill_remaining(ports, team, terminals, left, wait):
    st = team.load_state()
    base = copy.deepcopy(st)
    killed = []
    for seat, address, _ in left:
        try:
            terminals.kill(address)
        except TerminalError:
            continue
        record_kill(st[seat.key], ports.clock.now())
        killed.append(seat.display)
    if killed:
        team.save_state(st, base)
        ports.out(f"{team.product}: killed after {wait} s: {', '.join(killed)}")
    deadline = ports.clock.now() + _KILL_WAIT_S
    while (live := _running(team, terminals)) and (remaining := deadline - ports.clock.now()) > 0:
        ports.clock.sleep(min(5, remaining))
    return live


def _running(team, terminals):
    """(session, address, status) for each session whose own terminal at its recorded address is live."""
    if terminals is None:
        return []
    st, running = team.load_state(), []
    for s in team.sessions():
        address = recorded_address(st.get(s.key, {}))
        if address is None:
            continue
        terminal = live_at(terminals, address)
        if own_terminal(terminal, team.product, s.agent):
            running.append((s, address, seat_status(terminal.status)))
    return running


def _unknown_at_end(team, terminals, reported):
    """A terminal gone now is an unknown owner only if down already named it; otherwise halt stopped it."""
    st = team.load_state()
    return [line for key, line in unknown_owner_lines(terminals, team, st).items()
            if line in reported or terminal_at(terminals, recorded_address(st[key])) is not None]


def _clean_build_output(ports, team):
    """Run make zone-clean in each zone worktree where no process is working."""
    folders = ports.zone_folders(team, team.team_json()["lanes"])
    env = dict(ports.env, CODETEAM_HOME=str(CT_HOME))
    for folder in folders:
        if not own_work_tree(ports.git, ports.files, folder):
            continue
        if ports.someone_inside(folder):
            ports.out(f"{team.product}: left build output in {folder} (a process is working there)")
            continue
        done = ports.proc.run(zone_clean_argv(folder, CT_HOME), cwd=str(folder), env=env, stdin=None)
        ports.out(f"{team.product}: build output cleaned in {folder}" if done.returncode == 0
              else f"{team.product}: make zone-clean failed in {folder}")
