from __future__ import annotations

from dan.manifest import launch

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def launch_flags(t, name, agent, mode, model) -> list[str]:
    """The claude flags a seat starts with that come from its launch target and the manifest: agent, model, effort,
    permission mode, and isolate's two flags, in that order."""
    return launch.flag_words(agent, model, t.effort_of(name), mode, t.isolate)
