from pathlib import Path
p=Path("/Users/bob/devlop/codeteam/bin/codeteam"); s=p.read_text()
def sub(o,n):
    global s; assert s.count(o)==1,o[:60]; s=s.replace(o,n)
fn='''
PATROL_IDLE_MIN = 20       # a coordinator quiet this long with open work is idle with work
PATROL_DEAD_MIN = 60       # a lead worktree untouched this long, nobody inside, is dead


def _lead_paths(t, n, ids):
    """Worktree paths for the lead ids on a ledger row (lane requests/ first, then the store)."""
    out = []
    for i in ids:
        i = i if i.startswith("agent-") or "/" in i else f"agent-{i}"
        for cand in (Path(i), t.lane_dir(n) / "requests" / i, Path(t.repo) / ".claude" / "worktrees" / i):
            if cand.is_dir():
                out.append(cand); break
    return out


def cmd_patrol(t: Team, args):
    """Cron, every 30 minutes. Find what Orc would otherwise learn only by asking:
    coordinators idle with open work, leads that died, and lanes running one
    request at a time with more queued. Posts one REQUEST to the orchestrator
    when there is something new to act on; silent otherwise."""
    team = load_team(t); reg = load_json(registry_file(t), {}); now = time.time()
    flags = []
    for n, r in sorted(team["lanes"].items()):
        e = reg.get(n, {})
        rows = []
        led = lane_wt(t, n, r) / ".ledger.md"
        if led.exists():
            for line in led.read_text(errors="ignore").splitlines():
                parts = [x.strip() for x in line.split("·")]
                if len(parts) == 3:
                    rows.append(parts)
        if not rows:
            continue
        active, dead = [], []
        for name, stage, wts in rows:
            if stage == "queued":
                continue
            ps = _lead_paths(t, n, [w for w in wts.split(",") if w and w != "-"])
            live = [x for x in ps if _someone_inside(x) or now - _last_activity(x) < PATROL_DEAD_MIN * 60]
            (active if live else dead).append(name)
        queued = [x[0] for x in rows if x[1] == "queued"]
        tr = e.get("transcript")
        quiet = (now - Path(tr).stat().st_mtime) / 60 if tr and Path(tr).exists() else None
        awake = e.get("state") == "awake" and _rt().alive(e.get("pid"))
        if awake and quiet is not None and quiet >= PATROL_IDLE_MIN and not active and (queued or dead):
            flags.append(f"{n}: IDLE WITH WORK, quiet {quiet:.0f} min, {len(queued)} queued ({', '.join(queued[:3])})")
        for d in dead:
            flags.append(f"{n}: DEAD LEAD on {d}, its worktree untouched {PATROL_DEAD_MIN}+ min and nothing running in it")
        if awake and len(queued) >= 2 and len(active) <= 1 and not (quiet is not None and quiet >= PATROL_IDLE_MIN):
            flags.append(f"{n}: SERIAL, {len(active)} lead running and {len(queued)} queued ({', '.join(queued[:4])})")
        if not awake and (queued or dead) and not waiting_files(t, n):
            flags.append(f"{n}: ASLEEP WITH WORK, {len(queued)} queued and nothing in its inbox to wake it")
    mark = t.home / "patrol-last.json"
    prev = set(load_json(mark, []))
    new = [f for f in flags if f not in prev]
    save_json(mark, flags)
    if args.dry_run:
        print("\\n".join(flags) or "nothing to act on"); return
    if not new:
        return
    text = ("PATROL: act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane its next queued request "
            "(sleep it first if it predates current settings). DEAD LEAD: tell the lane its lead is gone and to start a new "
            "one from the lead's worktree and the order. SERIAL: tell the lane which queued requests touch different "
            "files and can run as parallel leads. Lines: " + " | ".join(new))
    post(t, t.general, IDLE_SENDER, "REQUEST", t.orc_name(), text)
    print(f"patrol: posted {len(new)} new line(s) to {t.orc_name()}")

'''
sub("\ndef cmd_tick(t: Team, args):", fn + "\ndef cmd_tick(t: Team, args):")
sub('''    sp = p("sweep-accepted")\n''','''    sp = p("patrol")\n    sp.add_argument("--dry-run", action="store_true")\n    sp = p("sweep-accepted")\n''')
sub('"sweep-accepted": cmd_sweep_accepted,','"sweep-accepted": cmd_sweep_accepted, "patrol": cmd_patrol,')
p.write_text(s); print("ok")
