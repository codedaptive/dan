from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def launch_flags(t, name, agent, mode, model) -> list[str]:
    """The claude flags a seat starts with that come from its launch target and the manifest: agent, model, effort,
    permission mode, and isolate's two flags, in that order."""
    flags = []
    if agent:
        flags += ["--agent", agent]
    if model:
        flags += ["--model", model]
    if t.effort_of(name):
        flags += ["--effort", t.effort_of(name)]
    if mode:
        flags += ["--permission-mode", mode]
    if t.isolate:
        # Verified 2026-10-13: these two flags take a session from 130 MCP
        # tools (the user's Moot estate, user plugins) to none.
        flags += ["--setting-sources", "project,local", "--strict-mcp-config"]
    return flags
