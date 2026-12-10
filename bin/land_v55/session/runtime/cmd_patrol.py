from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs

# One line per lead of a row, by the state lead_states reads from its records (SPEC-api-retry-wait §4.6).
_LEAD_LINES = {"dead": "{n}: DEAD LEAD on {row}: {id}, {what} (since {since})",
               "blocked": "{n}: BLOCKED LEAD on {row}: {id} waits on {what}, since {since}",
               "retry wait": "{n}: RETRY WAIT LEAD on {row}: {id}, since {since}",
               "quiet": "{n}: QUIET LEAD on {row}: {id}, {what}, since {since}",
               "handed back": "{n}: HANDED BACK LEAD on {row}: {id}, at {since}",
               "not found": "{n}: LEAD NOT FOUND on {row}: {id}"}


def _has_lead(t: Team, n: str, wts: str) -> bool:
    """A queued row's lead: an agent- token in its tree field, or an id there that resolves to a tree."""
    ids = [i.strip() for i in wts.split(",") if i.strip() not in ("", "-")]
    return any(i.startswith("agent-") for i in ids) or bool(ids and host._lead_paths(t, n, ids))


def cmd_patrol(t: Team, args):
    """Cron, every 30 minutes. Find what Orc would otherwise learn only by asking:
    coordinators idle with open work (a queued request or a dead lead), each lead's
    state as its records show it among its coordinator's helpers as it runs now (a
    handed-back lead names the return; a lead not there is LEAD NOT FOUND, never
    dead), and awake lanes with a queued request no lead has taken up, whatever
    else runs. Posts one REQUEST to the orchestrator when there is something new
    to act on; silent otherwise."""
    team = host.load_team(t); reg = host.load_json(host.registry_file(t), {}); now = host.time.time()
    flags = []
    for n, r in sorted(team["lanes"].items()):
        e = reg.get(n, {})
        rows, active, dead, parked, queued, states = host.lane_states(t, n, r, now, e.get("transcript"))
        if not rows:
            continue
        returned = [row for row, leads in states.items() if leads and all(lead[1] == "handed back" for lead in leads)]
        quiet = host.transcript_quiet_min(e, now)
        awake = e.get("state") == "awake" and host._rt().alive(e.get("pid"))
        if awake and quiet is not None and quiet >= host.PATROL_IDLE_MIN and not active and (queued or dead):
            flags.append(f"{n}: IDLE WITH WORK, quiet {quiet:.0f} min, {len(queued)} queued ({', '.join(queued[:3])})")
        flags += [_LEAD_LINES[kind].format(n=n, row=row, id=lead, what=what, since=since)
                  for row, leads in states.items() if row in active or row in dead or row in returned
                  for lead, kind, what, since in leads]
        unled = [row[0] for row in rows if row[1] == "queued" and not _has_lead(t, n, row[2])]
        if awake and unled and not (quiet is not None and quiet >= host.PATROL_IDLE_MIN):
            flags.append(f"{n}: SERIAL, {len(active)} lead running and {len(unled)} queued with no lead ({', '.join(unled[:4])})")
        if parked:
            # The patrol skips a waiting row by any WAIT_STAGE word ('waits for' among them) on every team, and by an
            # awaited feature the stage names (_row_waits); only a team without the landing tool awaits a feature.
            hint = ('stage it "waits for <what>"' if host.landing(t) else
                    'stage it "waits for <what>", or await its feature and stage it "waiting <feature>"')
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
