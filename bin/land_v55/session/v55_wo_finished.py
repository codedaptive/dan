from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def v55_wo_finished(t):
    """finished(ref) for branch_leftovers under [land] v55: whether the work order a wo ref names (its last path part)
    is finished by the landing tool's records of it in <root>/land/wo, never by git. In order: a live record <wo>.json
    -> not finished; a truthy "held" on <wo>.landed.json or <wo>.retired.json -> not finished; a retired record
    (<wo>.retired.json, written by wo-retire and by retire_request's callers: folder-remove, join, zit, abandoned
    folders) exists -> finished; otherwise (landed only, no record, or a team with no root) not finished. A landed
    record alone does not finish a work order: nothing on it names the published change it went out in."""
    root = getattr(t, "root", None)
    if not root:
        return lambda ref: False
    records = host.Path(root) / "land" / "wo"

    def finished(ref):
        wo = ref.rsplit("/", 1)[-1]
        live, landed, retired = (records / f"{wo}{s}" for s in (".json", ".landed.json", ".retired.json"))
        if live.exists():
            return False
        if any(isinstance(r := host.load_json(p, None), dict) and r.get("held") for p in (landed, retired)):
            return False
        return retired.exists()
    return finished
