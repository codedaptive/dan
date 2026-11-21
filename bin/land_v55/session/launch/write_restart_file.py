from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def write_restart_file(t):
    """A file the user double-clicks in Finder to bring the orchestrator back after a
    restart. Terminal opens .command files; it runs the orchestrator in that window."""
    f = t.restart_file()
    f.write_text("#!/bin/bash\n"
                 f"# Restarts {t.orc_name()} in this window. Then tell it: bring the team up.\n"
                 f"exec '{host.TOOL}' launch '{t.manifest}' orc --here\n")
    f.chmod(0o755)
