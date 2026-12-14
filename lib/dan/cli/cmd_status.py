from dan.policy.real_mail import real_mail


def cmd_status(ports, team, rt, a):
    ws = rt.workspace(create=False)
    obs = rt.observe(ws) if ws else {}
    counts = rt.store.counts()
    st = team.load_state()
    now = ports.clock.now()
    # A non-atomic writer or damaged file can leave no valid timestamp; omit the beat in that case.
    try:
        age = now - int(ports.files.read_text(team.dir / "heartbeat").strip())
    except (OSError, ValueError):
        age = None
    ports.out(f"codeteam2 {team.product}: herdr session {team.herdr_session}, workspace {ws or '-'}, "
          f"loop {'alive' if rt.loop_alive() else 'NOT RUNNING'}"
          f"{f' (beat {int(age)}s ago)' if age is not None else ''}, lane cap {team.cap}"
          f"{'  HALTED: starts and types nothing' if team.halted() else ''}")
    ports.out(f"  {'session':22} {'state':9} {'for':>6}  {'waiting':>7} {'delivered':>9}  pane")
    for s in team.sessions():
        status, pane = obs.get(s.key, ("absent", None, None))[:2]
        since = st.get(s.key, {}).get("state_since")
        dur = f"{int((now - since) / 60)}m" if since else ""
        c = counts.get(s.key, {})
        rec = st.get(s.key, {})
        notes = []
        if team.held(s.key):
            notes.append("HELD")
        # Only for a session herdr shows running: the state file can be stale while the loop is down.
        if status != "absent" and rec.get("prompt_first_seen"):
            notes.append(f"permission prompt {int((now - rec['prompt_first_seen']) / 60)}m")
        elif status != "absent" and rec.get("draft_since"):
            notes.append(f"TYPING {int((now - rec['draft_since']) / 60)}m (mail held)")
        if status != "absent" and rec.get("view_since"):
            notes.append(f"SHOWS {rec.get('view')}'s VIEW {int((now - rec['view_since']) / 60)}m (mail held)")
        # A running seat whose process the identity check refused: the loop sends it nothing, so its herdr status
        # would mislead (identity_refused).
        if status != "absent" and rec.get("unknown_owner"):
            notes.append(rec["unknown_owner"])
            status = "unknown"
        if rec.get("restart_pending"):
            notes.append("restart pending")
        if rec.get("api_error"):
            notes.append(f"API ERROR: {rec['api_error'][:60]}")
        # A ride-along is delivered only with a real message, so it is not counted as waiting.
        waiting = len(real_mail(rt.store.pending(s.key, held=True)))
        ports.out(f"  {s.display:22} {status:9} {dur:>6}  {waiting:>7} "
              f"{c.get('delivered', 0):>9}  {pane or '-'}{'  ' + '; '.join(notes) if notes else ''}")
    from dan.patrol.latest import latest
    at, lines = latest(ports.files, team.dir / "patrol.json")
    if lines:
        ports.out(f"  patrol ({int((now - at) / 60)} min ago):")
        for x in lines[:8]:
            ports.out(f"    {x[:160]}")
    mine = [m for m in rt.store.recent(limit=200) if m["target"] == "user"][-3:]
    if mine:
        ports.out("  for you (latest):")
        for m in mine:
            ports.out(f"    #{m['id']} {m['ts'][11:16]} {m['kind']} from {m['sender']}: {' '.join(m['body'].split())[:150]}")
