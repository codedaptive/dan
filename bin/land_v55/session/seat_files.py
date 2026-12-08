from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

# Each <cwd>/.claude entry (host.CLAUDE_ENTRIES) by what a change to it needs, in the order the listing's keys take;
# a "none" entry needs nothing and is not listed.
_KINDS = {"rules": ("reread", "rules"), "skills": ("reread", "skills"), "commands": ("reread", "commands"),
          "hooks": ("none", None), "agents": ("restart", "agents"), "settings.json": ("restart", "settings")}


def seat_files(t, team, seats=()) -> dict:
    """{"team": t.product, "seats": {seat: {"reread": {role, rules, skills, commands}, "restart": {agents, settings,
    mcp, env}}}}: per seat (orc, the assistants, the lanes; only `seats` when given), the files it reads, at
    the path it reads them from (<cwd>/.claude links not resolved), grouped by what a change to them needs: a re-read
    of the role, or a restart. commands are re-read: a command loads when it is invoked, not at start. hooks need
    nothing: a hook script runs from the live checkout on each call, and its config is in settings.json, a restart.
    role is empty when the seat's role file is missing. env holds values, not files, as v1's launch script computes
    them (a loop-run seat adds the loop's own): {"flags": launch_flags, "exports": launch_exports as [name, value]
    pairs (null for an unset), "settings": its --settings object}. Exits naming any of `seats` that is not a seat of
    the team, or any .claude entry with no kind."""
    unmapped = [e for e in host.CLAUDE_ENTRIES if e not in _KINDS]
    if unmapped:
        host.sys.exit(f"seat-files: no kind for .claude entry: {', '.join(unmapped)}")
    names = ["orc", *t.assistants, *team["lanes"]]
    unknown = [s for s in seats if s not in names]
    if unknown:
        host.sys.exit(f"not a seat of {t.product}: {', '.join(unknown)}")
    out = {}
    for name in seats or names:
        cwd, display, agent, role, mode, model = host.launch_target(t, team, name)
        claude = cwd / ".claude"
        groups = {"reread": {"role": [str(role)] if role.is_file() else []}, "restart": {}}
        for entry, (group, kind) in _KINDS.items():
            if group != "none" and entry in host.CLAUDE_ENTRIES:
                path = claude / entry
                groups[group][kind] = ([str(path)] if path.is_file() else []) if kind == "settings" else _files(path)
        groups["restart"]["mcp"] = [str(host.MCP_FILE)] if host.MCP_FILE.exists() else []
        groups["restart"]["env"] = {"flags": host.launch_flags(t, name, agent, mode, model),
                                    "exports": [[k, v] for k, v in host.launch_exports(t, name, display, model)],
                                    "settings": host.launch_settings(t, name, display)}
        out[name] = groups
    return {"team": t.product, "seats": out}


def _files(folder: Path) -> list[str]:
    """Every regular file under folder, through its links, as folder/<relative path>; dot names skipped."""
    found = []
    for dirpath, dirnames, filenames in host.os.walk(folder, followlinks=True):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        found += [str(host.Path(dirpath) / f) for f in filenames
                  if not f.startswith(".") and host.os.path.isfile(host.os.path.join(dirpath, f))]
    return sorted(found)
