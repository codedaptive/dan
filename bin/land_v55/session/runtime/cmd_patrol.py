from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def cmd_patrol(t: Team, args):
    """Cron, every 30 minutes. Find what Orc would otherwise learn only by asking:
    coordinators idle with open work, leads that died, and lanes running one
    request at a time with more queued. Posts one REQUEST to the orchestrator
    when there is something new to act on; silent otherwise."""
    team = host.load_team(t); reg = host.load_json(host.registry_file(t), {}); now = host.time.time()
    flags = []
    for n, r in sorted(team["lanes"].items()):
        e = reg.get(n, {})
        rows, active, dead, parked, queued = host.lane_work(t, n, r, now)
        if not rows:
            continue
        quiet = host.transcript_quiet_min(e, now)
        awake = e.get("state") == "awake" and host._rt().alive(e.get("pid"))
        if awake and quiet is not None and quiet >= host.PATROL_IDLE_MIN and not active and (queued or dead):
            flags.append(f"{n}: IDLE WITH WORK, quiet {quiet:.0f} min, {len(queued)} queued ({', '.join(queued[:3])})")
        for d in dead:
            flags.append(f"{n}: DEAD LEAD on {d}, its worktree untouched {host.PATROL_DEAD_MIN}+ min and nothing running in it")
        if awake and len(queued) >= 2 and len(active) <= 1 and not (quiet is not None and quiet >= host.PATROL_IDLE_MIN):
            flags.append(f"{n}: SERIAL, {len(active)} lead running and {len(queued)} queued ({', '.join(queued[:4])})")
        if parked:
            # The patrol skips a waiting row by the stage words only on a landing team; elsewhere by an awaited
            # feature the stage names (lane_work).
            hint = 'stage it "waits for <what>"' if host.landing(t) else 'await its feature and stage it "waiting <feature>"'
            flags.append(f"{n}: {parked} ledger row(s) past queued with no live lead for a day or more; close or "
                         f"requeue them (a row that waits on purpose: {hint}; a running lead's row names its tree)")
        if not awake and queued and not host.waiting_files(t, n):
            flags.append(f"{n}: ASLEEP WITH WORK, {len(queued)} queued and nothing in its inbox to wake it")
    # Bob's branch rule (2026-10-23): leftovers are reported the day they appear.
    try:
        el, er, um, *_ = host.branch_leftovers(t, team)
        if el or er or um:
            flags.append(f"BRANCHES: {len(el)} here and {len(er)} on GitHub outside the rule, {len(um)} not mirrored "
                         f"(codeteam branch-audit lists them): " + ", ".join((el + er + um)[:6]))
    except Exception as e:   # a patrol must not fail on the audit
        host.say_line(f"patrol: branch audit skipped ({type(e).__name__}: {e})")
    mark = t.home / "patrol-last.json"
    prev = set(host.load_json(mark, []))
    new = [f for f in flags if f not in prev]
    if args.dry_run:
        # A dry run must not move the marker, or the next real patrol skips these lines.
        print("\n".join(flags) or "nothing to act on"); return
    host.save_json(mark, flags)
    if not new:
        return
    text = host.patrol_preamble(t) + " | ".join(new)
    host.post(t, t.general, host.IDLE_SENDER, "REQUEST", t.orc_name(), text)
    print(f"patrol: posted {len(new)} new line(s) to {t.orc_name()}")
