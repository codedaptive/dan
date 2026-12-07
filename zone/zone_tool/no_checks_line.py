"""The line saying a lane, or the orc zone, lists no checks (no_checks_line)."""


def no_checks_line(name: str, level: str | None = None) -> str:
    """`ccjin: lane <name> lists no <level> checks (jin_checks.<level>)`; for the orc zone (name "orc", whose lists are
    the manifest's top-level table: session_lane) `ccjin: the orc zone lists no <level> checks
    (orchestrator_jin_checks.<level>)`. With no level, `no checks` and the table alone."""
    subject, table = ("the orc zone", "orchestrator_jin_checks") if name == "orc" else (f"lane {name}", "jin_checks")
    return (f"ccjin: {subject} lists no checks ({table})" if level is None
            else f"ccjin: {subject} lists no {level} checks ({table}.{level})")
