from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def trust_step(t, team) -> None:
    """Trust the team's launch folders in ~/.claude.json and say how many, or say the step was skipped when the
    manifest sets trust = false."""
    if t.m.get("trust", True):
        ok, _ = host.trust_folders(host.launch_dirs(t, team))
        host.say_line(f"trusted {ok} launch folders in ~/.claude.json")
    else:
        host.say_line(f"trust = false in {t.manifest}: skipped the ~/.claude.json trust step")
