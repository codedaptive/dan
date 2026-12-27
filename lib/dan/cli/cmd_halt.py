import copy
import datetime as dt

from dan.model.errors import TerminalError
from dan.paths.zone_clean_argv import zone_clean_argv
from dan.scheduler.answer_exit_dialog import answer_exit_dialog
from dan.scheduler.end_turn import end_turn
from dan.scheduler.recorded_address import recorded_address
from dan.scheduler.seat_status import seat_status
from dan.team.constants import CT_HOME
from dan.team.own_work_tree import own_work_tree

from .cmd_down import cmd_down

_KILL_WAIT_S = 15


def cmd_halt(ports, team, rt, a) -> None:
    """Keep the team down, interrupt working seats after --grace and kill remaining seats after --wait."""
    from types import SimpleNamespace
    halted = team.home / "HALTED"
    ports.files.write_text(halted, a.reason or f"Halted by Bob {dt.datetime.fromtimestamp(ports.clock.now()):%Y-%m-%d %H:%M} (codeteam2 halt). "
                      "Remove this file, or run codeteam2 unhalt, to let the team start again.\n")
    ports.out(f"{team.product}: HALTED ({halted})")
    cmd_down(ports, team, rt, SimpleNamespace(close=False))
    start, nudged = ports.clock.now(), set()
    while left := _running(team, rt.terminals):
        if ports.clock.now() - start > a.wait:
            _kill_remaining(ports, team, rt.terminals, left, a.wait)
            break
        for s, address, status in left:
            try:
                text = rt.terminals.read(address, lines=20)
            except TerminalError:
                text = ""
            if rt.ports.screen.exit_dialog(text):
                try:
                    key = answer_exit_dialog(rt.terminals, rt.ports.screen, address, "1. Exit and stop tasks")
                except TerminalError:
                    continue
                if key == "enter":
                    ports.out(f"{s.display}: background work stopped, exiting")
            elif status == "working" and ports.clock.now() - start > a.grace and s.key not in nudged:
                nudged.add(s.key)
                end_turn(ports.out, rt.terminals, s, address)
        ports.clock.sleep(5)
    ports.out(f"{team.product}: every session has exited")
    _clean_build_output(ports, team)


def _kill_remaining(ports, team, terminals, left, wait):
    st = team.load_state()
    base = copy.deepcopy(st)
    killed = []
    for seat, address, _ in left:
        try:
            terminals.kill(address)
        except TerminalError:
            continue
        st[seat.key]["stop_reason"] = "killed"
        killed.append(seat.display)
    if killed:
        team.save_state(st, base)
        ports.out(f"{team.product}: killed after {wait} s: {', '.join(killed)}")
    deadline = ports.clock.now() + _KILL_WAIT_S
    while live := _running(team, terminals):
        remaining = deadline - ports.clock.now()
        if remaining > 0:
            ports.clock.sleep(min(5, remaining))
            continue
        ports.out(f"{team.product}: not ended after the kill: " + ", ".join(s.display for s, _, _ in live))
        _clean_build_output(ports, team)
        raise SystemExit(1)


def _running(team, terminals):
    """(session, address, status) for each session whose recorded address is live."""
    if terminals is None:
        return []
    st, running = team.load_state(), []
    for s in team.sessions():
        address = recorded_address(st.get(s.key, {}))
        if address is None:
            continue
        try:
            terminal = terminals.get(address)
        except TerminalError as error:
            if error.kind != "not_found":
                raise
            continue
        if terminal.state == "live":
            running.append((s, address, seat_status(terminal.status)))
    return running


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
