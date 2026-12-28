import copy

from dan.scheduler.constants import STOP_WAIT_S
from dan.scheduler.listed_seats import listed_seats
from dan.scheduler.recorded_address import recorded_address
from dan.scheduler.remove_finished_terminals import remove_finished_terminals
from dan.scheduler.unknown_owner_line import unknown_owner_line
from dan.scheduler.wait_ended import wait_ended
from dan.timefmt.stamp import Stamp, stamp


def cmd_down(ports, team, rt, a) -> list[str]:
    """Returns the unknown-owner lines it printed."""
    ports.files.remove(team.dir / "up", missing_ok=True)
    ports.files.write_text(team.dir / "down", stamp(ports.clock.now(), Stamp.NAIVE) + "\n")
    ports.clock.sleep(team.poll_s + 0.5)
    st = team.load_state()
    base = copy.deepcopy(st)
    obs = listed_seats(rt.terminals, team, st)
    reported, stopped, left = [], {}, []
    for s in team.sessions():
        if obs[s.key][0] == "absent":
            if line := unknown_owner_line(rt.terminals, team.product, s, st.get(s.key, {})):
                ports.out(line)
                reported.append(line)
            continue
        if not rt.stop(s, st):
            ports.out(f"{s.display}: left running (unsent text in its input box, a permission prompt, "
                      f"the terminal refused /exit, or its exit question went before it was answered: "
                      f"left for a person)")
            left.append(recorded_address(st[s.key]))
        elif (address := recorded_address(st[s.key])) is not None:
            stopped[address] = s.display
    team.save_state(st, base)
    still = []
    if not team.halted():
        still = wait_ended(rt.terminals, ports.clock, stopped, STOP_WAIT_S)
        for address in still:
            ports.out(f"{stopped[address]}: still running after {STOP_WAIT_S} s")
    if a.close:
        remove_finished_terminals(rt.terminals, team, st, [*still, *filter(None, left)], ports.out)
    return reported
