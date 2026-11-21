from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def make_session_folders(t, name, channel=True):
    """ledger/ (medium term, backed up) and scratchpad/ (short term, excluded
    from Time Machine) for one session."""
    led = t.ledger(name)
    (led / "reports").mkdir(parents=True, exist_ok=True)
    (led / "memory").mkdir(parents=True, exist_ok=True)
    for f, title in (("todo.md", "Todo"), ("issues.md", "Issues")):
        if not (led / f).exists():
            (led / f).write_text(f"# {title}\n\n## Open\n\n## Closed\n")
    if channel:
        (led / "channel.log").touch()
    sp = t.scratchpad(name)
    if not sp.exists():
        sp.mkdir(parents=True)
        r = host.subprocess.run(["tmutil", "addexclusion", str(sp)], capture_output=True, text=True)
        if r.returncode:
            host.warn(f"Time Machine exclusion failed for {sp}: {r.stderr.strip()}")
