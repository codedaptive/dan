from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def sweep_scratchpads(t: Team, team, dry_run: bool):
    """Empty scratchpads: all of it for a session that is asleep; for a running
    one, only entries untouched for SCRATCH_AGE_HOURS hours."""
    reg = host.load_json(host.registry_file(t), {})
    sessions = host.load_json(t.sessions_file, {})
    cutoff = host.time.time() - host.SCRATCH_AGE_HOURS * 3600
    for n in [*team["lanes"], *t.assistants]:
        pad = t.scratchpad(n)
        if not pad.is_dir() or pad.is_symlink():
            continue
        # Asleep only when the registry says so and no process of the session runs: a
        # launch whose pid was never recorded is live (2026-10-21: nine lanes at
        # "launching" had their temp folders emptied under them).
        e = reg.get(n, {})
        sid = sessions.get(n, {}).get("id", "")
        asleep = (e.get("state") == "asleep" and not host._rt().alive(e.get("pid"))
                  and not (sid and host.session_live(sid)) and not host._lane_process(t, n))
        gone = 0
        for entry in pad.iterdir():
            try:
                if (asleep or host.newest_mtime(entry) < cutoff) and host.remove_inside(pad, entry, dry_run):
                    gone += 1
            except FileNotFoundError:
                continue
        if gone:
            host.say_line(f"{n}: scratchpad {'would clear' if dry_run else 'cleared'} {gone} entr{'y' if gone == 1 else 'ies'}")
