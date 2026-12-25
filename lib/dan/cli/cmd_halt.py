import copy
import datetime as dt

from dan.model.errors import TerminalError
from dan.paths.zone_clean_argv import zone_clean_argv
from dan.scheduler.identity_refused import identity_refused
from dan.scheduler.recorded_address import recorded_address
from dan.scheduler.seat_status import seat_status
from dan.seat.stop_seat import stop_seat
from dan.team.constants import CT_HOME
from dan.team.own_work_tree import own_work_tree

from .cmd_down import cmd_down


def cmd_halt(ports, team, rt, a):
    """Shut the team down and keep it down (Bob, 2026-11-04: one command for it): write team/HALTED, send every
    session /exit, answer Claude Code's "Background work is running" with "Exit and stop tasks", and after
    --grace seconds interrupt a session still mid-turn, then /exit, at its recorded address. The dialog's answer goes
    only to a session whose process is the one its start recorded (identity_refused); to any other, none, and its
    record names the unknown owner. Waits up to --wait seconds and says who is left, then removes the build output (`make zone-clean`) of each zone folder no process is working in.
    cmd_down saves its forced stops, so the loop may answer the same question too, by its stop_reason "asked":
    both answer "Exit and stop tasks".
    `codeteam2 unhalt` undoes the halt."""
    from types import SimpleNamespace
    halted = team.home / "HALTED"
    ports.files.write_text(halted, a.reason or f"Halted by Bob {dt.datetime.fromtimestamp(ports.clock.now()):%Y-%m-%d %H:%M} (codeteam2 halt). "
                      "Remove this file, or run codeteam2 unhalt, to let the team start again.\n")
    ports.out(f"{team.product}: HALTED ({halted})")
    cmd_down(ports, team, rt, SimpleNamespace(close=False))
    start, nudged = ports.clock.now(), set()
    while True:
        left = _running(team, rt.terminals)
        if not left:
            ports.out(f"{team.product}: every session has exited")
            _clean_build_output(ports, team)
            return
        if ports.clock.now() - start > a.wait:
            ports.out(f"{team.product}: still running after {a.wait} s: "
                  + ", ".join(f"{s.display} ({status})" for s, _, status in left))
            _clean_build_output(ports, team)
            raise SystemExit(1)
        for s, address, status in left:
            try:
                screen = rt.herdr.agent_read(s.agent, lines=15)
            except Exception:
                screen = ""
            if "Exit and stop tasks" in screen:
                if _owned(ports, team, rt, s, "not answered"):
                    rt.herdr.agent_send_keys(s.agent, "enter")
                    ports.out(f"{s.display}: background work stopped, exiting")
            elif status == "working" and ports.clock.now() - start > a.grace and s.key not in nudged:
                nudged.add(s.key)
                _end_turn(ports, rt.terminals, s, address)
        ports.clock.sleep(5)


def _owned(ports, team, rt, s, refused):
    """True when s's process is the one its start recorded (identity_refused). Otherwise no key may go to it:
    the record, now naming the unknown owner, is saved, "<display>: <unknown owner>; <refused>" is printed,
    and False."""
    st = team.load_state()
    base = copy.deepcopy(st)
    owner = identity_refused(rt, s, st.setdefault(s.key, {}))
    if not owner:
        return True
    team.save_state(st, base)
    ports.out(f"{s.display}: {owner}; {refused}")
    return False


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


def _end_turn(ports, terminals, s, address):
    """Interrupt a session still mid-turn, then /exit, even when the interrupt fails."""
    try:
        terminals.interrupt(address)
    except TerminalError as error:
        ports.out(f"{s.display}: not interrupted: {error}")
    else:
        ports.out(f"{s.display}: interrupted mid-turn, exiting")
    try:
        stop_seat(terminals, address)
    except TerminalError as error:
        ports.out(f"{s.display}: /exit not sent: {error}")


def _clean_build_output(ports, team):
    """Run land's `make zone-clean` in each zone folder of the team: each lane's standing worktree and, under
    branch flow v5.5, each folder in zwt/. zone.mk's CLEAN_DIRS says which folders are build output, so v2 keeps
    no list. A folder that is not its own git work tree is skipped, and so is one a process is working in (the
    sweep's check), since the timeout exit gets here with sessions still running."""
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
