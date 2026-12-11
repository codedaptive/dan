# stated_levels: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stated_levels(team, base, tip, rec=None):
    """What a work order says its documents' version level is (Bob, 2026-11-09, moot Q-40): `Doc-Level: major|minor|
    patch` in a commit of its own applies to every governed document it changed; `Doc-Level: <repo path> <level>` to
    that document only, and wins over the general line. `land --doc-level` records the same. The highest stated wins.
    Returns ({path: level}, general level or None)."""
    text = out(team.repo, "log", "--no-merges", "--format=%B", f"{base}..{tip}") if base and tip else ""
    stated = [(m.group(1), m.group(2).lower()) for m in DOC_LEVEL.finditer(text)]
    stated += [(x.get("doc"), x["level"]) for x in (rec or {}).get("doc_level", [])]
    per, general = {}, None
    for path, level in stated:
        if path:
            per[path] = max(per.get(path, level), level, key=LEVELS.index)
        else:
            general = max(general or level, level, key=LEVELS.index)
    return per, general
