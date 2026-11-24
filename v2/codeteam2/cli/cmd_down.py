import copy
import datetime as dt
import time


def cmd_down(team, rt, a):
    (team.dir / "up").unlink(missing_ok=True)
    # From here the loop starts, prompts and stops nothing; it still answers a session's exit question.
    (team.dir / "down").write_text(dt.datetime.now().isoformat(timespec="seconds") + "\n")
    time.sleep(team.poll_s + 0.5)        # let a tick already under way finish before the /exits go out
    ws = rt.workspace(create=False)
    if not ws:
        print("no workspace")
        return
    obs = rt.observe(ws)
    st = team.load_state()
    base = copy.deepcopy(st)
    for s in team.sessions():
        if obs.get(s.key, ("absent",))[0] != "absent":
            if not rt.stop(s, st):
                print(f"{s.display}: left running (unsent text in its input box, herdr refused /exit, "
                      f"or its exit question went before it was answered: left for a person)")
    # Saved so the loop sees the stops and answers each session's exit question by its stop_reason.
    team.save_state(st, base)
    if a.close:
        time.sleep(3)
        rt.herdr.workspace_close(ws)
        print(f"workspace {ws} closed")
