import copy

from dan.timefmt.stamp import Stamp, stamp


def cmd_down(ports, team, rt, a):
    ports.files.remove(team.dir / "up", missing_ok=True)
    # From here the loop starts, prompts and stops nothing; it still answers a session's exit question.
    ports.files.write_text(team.dir / "down", stamp(ports.clock.now(), Stamp.NAIVE) + "\n")
    ports.clock.sleep(team.poll_s + 0.5)        # let a tick already under way finish before the /exits go out
    ws = rt.workspace(create=False)
    if not ws:
        ports.out("no workspace")
        return
    obs = rt.observe(ws)
    st = team.load_state()
    base = copy.deepcopy(st)
    unknown = []
    for s in team.sessions():
        if obs.get(s.key, ("absent",))[0] != "absent":
            # Cleared first, so after the stop the record names an unknown owner only when this stop's
            # identity check (its first step) refused it.
            st.setdefault(s.key, {})["unknown_owner"] = None
            if not rt.stop(s, st):
                ports.out(f"{s.display}: left running (unsent text in its input box, a permission prompt, herdr "
                      f"refused /exit, an unknown owner in its pane, or its exit question went before it was "
                      f"answered: left for a person)")
            if st[s.key]["unknown_owner"]:
                unknown.append(s.display)
    # Saved so the loop sees the stops and answers each session's exit question by its stop_reason.
    team.save_state(st, base)
    if a.close and unknown:
        # Closing the workspace would end the process the identity check left alone.
        ports.out(f"workspace {ws} kept: unknown owner in {', '.join(unknown)}")
    elif a.close:
        ports.clock.sleep(3)
        rt.herdr.workspace_close(ws)
        ports.out(f"workspace {ws} closed")
