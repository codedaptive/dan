from dan.policy.real_mail import real_mail
from dan.scheduler.listed_seats import listed_seats


def _notes(rec, now, held, running):
    notes = ["HELD"] if held else []
    if running:
        if rec.get("prompt_first_seen"):
            notes.append(f"permission prompt {int((now - rec['prompt_first_seen']) / 60)}m")
        elif rec.get("draft_since"):
            notes.append(f"TYPING {int((now - rec['draft_since']) / 60)}m (mail held)")
        if rec.get("view_since"):
            notes.append(f"SHOWS {rec.get('view')}'s VIEW {int((now - rec['view_since']) / 60)}m (mail held)")
    if rec.get("restart_pending"):
        notes.append("restart pending")
    if rec.get("api_error"):
        notes.append(f"API ERROR: {rec['api_error'][:60]}")
    return '  ' + '; '.join(notes) if notes else ''


def cmd_status(ports, team, rt, a):
    ws = rt.workspace(create=False)
    counts = rt.store.counts()
    st = team.load_state()
    obs = listed_seats(rt.terminals, team, st)
    now = ports.clock.now()
    try:
        age = now - int(ports.files.read_text(team.dir / "heartbeat").strip())
    except (OSError, ValueError):
        age = None
    ports.out(f"codeteam2 {team.product}: herdr session {team.herdr_session}, workspace {ws or '-'}, "
          f"loop {'alive' if rt.loop_alive() else 'NOT RUNNING'}"
          f"{f' (beat {int(age)}s ago)' if age is not None else ''}, lane cap {team.cap}"
          f"{'  HALTED: starts and types nothing' if team.halted() else ''}")
    ports.out(f"  {'session':22} {'state':9} {'for':>6}  {'waiting':>7} {'delivered':>9}  address")
    for s in team.sessions():
        status, address, _ = obs[s.key]
        rec = st.get(s.key, {})
        since = rec.get("state_since")
        dur = f"{int((now - since) / 60)}m" if since else ""
        notes = _notes(rec, now, team.held(s.key), status != "absent")
        waiting = len(real_mail(rt.store.pending(s.key, held=True)))
        ports.out(f"  {s.display:22} {status:9} {dur:>6}  {waiting:>7} "
                  f"{counts.get(s.key, {}).get('delivered', 0):>9}  {address or '-'}{notes}")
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
