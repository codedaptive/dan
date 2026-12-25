import copy

from dan.scheduler.listed_seats import listed_seats
from dan.timefmt.stamp import Stamp, stamp


def cmd_down(ports, team, rt, a):
    ports.files.remove(team.dir / "up", missing_ok=True)
    ports.files.write_text(team.dir / "down", stamp(ports.clock.now(), Stamp.NAIVE) + "\n")
    ports.clock.sleep(team.poll_s + 0.5)
    st = team.load_state()
    base = copy.deepcopy(st)
    obs = listed_seats(rt.terminals, team, st)
    for s in team.sessions():
        if obs[s.key][0] != "absent" and not rt.stop(s, st):
            ports.out(f"{s.display}: left running (unsent text in its input box, a permission prompt, "
                      f"the terminal refused /exit, or its exit question went before it was answered: "
                      f"left for a person)")
    team.save_state(st, base)
    if a.close and (ws := rt.workspace(create=False)):
        rt.herdr.workspace_close(ws)
        ports.out(f"workspace {ws} closed")
