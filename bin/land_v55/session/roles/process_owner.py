"""The process owner: the team whose repo is TOOL_DIR, the harness itself. Process requests from every other team go
to its orchestrator, except a team's setup, which goes to creator."""
from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _is_tool_dir(repo) -> bool:
    return host.Path(repo).expanduser().resolve() == host.TOOL_DIR.expanduser().resolve()


def process_owner(t):
    """`t` when its repo is TOOL_DIR, else the first team over TOOL_DIR/teams/*.toml whose repo is, else None. Runs at
    every launch, so a manifest that does not load is skipped rather than raised."""
    if _is_tool_dir(t.repo):
        return t
    for m in sorted((host.TOOL_DIR / "teams").glob("*.toml")):
        try:
            o = host.Team(m)
        except (SystemExit, Exception):
            continue
        if _is_tool_dir(o.repo):
            return o
    return None
