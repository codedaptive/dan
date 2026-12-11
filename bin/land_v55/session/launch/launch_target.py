from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def launch_target(t, team, name):
    """-> (cwd, display name, agent, role file, permission mode, model)"""
    roles = t.home / "roles"
    if name == "orc":
        return (t.repo, t.orc_name(), t.orc_agent, roles / "orc.md",
                t.orc_permission_mode, t.orc_model)
    if name in t.assistants:
        a = t.assistants[name]
        return (t.assistant_cwd(name), name, a.get("agent", ""), roles / f"{name}.md",
                a.get("permission_mode", t.lane_permission_mode),
                a.get("model", host.docs_model(t) if a.get("agent") == "docs" else t.model))
    r = team["lanes"][name]
    # The lane session is its class's coder: it writes the code and uses subagents.
    return (host.lane_cwd(t, name, r), host.coord_name(name), t.lane_class_of(name)[2], roles / f"{name}.md",
            t.lane_permission_mode, t.lane_class_of(name)[0])
