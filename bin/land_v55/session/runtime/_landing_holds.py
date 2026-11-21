from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _landing_holds(t, tree: Path) -> bool:
    """v5: the landing tool holds the work order this tree belongs to, so no lead is at work in it: queued for
    landing, held (wo-hold), landed or retired, or sent back by a landing conflict (<wo>.bounce.txt) with nothing done
    in the tree since. The bounce file is never removed, so a tree that moved after it is judged as usual: a lead
    resolving the conflict that then dies is still a DEAD LEAD (Orc-Moot #3996: a set bounced at Stage 4 waits for a
    promote, and its members were DEAD LEAD every round)."""
    if not getattr(t, "root", None):
        return False
    d = host.Path(t.root) / "land" / "wo"
    wo = tree.name
    if (d / f"{wo}.landed.json").exists() or (d / f"{wo}.retired.json").exists():
        return True
    rec = host.load_json(d / f"{wo}.json", None)
    if not isinstance(rec, dict):
        return False
    if rec.get("queued") or rec.get("held"):
        return True
    try:
        return (d / f"{wo}.bounce.txt").stat().st_mtime >= host._last_activity(tree)
    except OSError:
        return False
