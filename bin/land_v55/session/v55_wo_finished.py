from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def v55_wo_finished(t):
    """finished(ref) for branch_leftovers under [land] v55: whether the work order a wo ref names (its last path part)
    is finished by the landing tool's records of it in <root>/land/wo, never by git. In order: a live record <wo>.json
    -> not finished; a truthy "held" on <wo>.landed.json or <wo>.retired.json -> not finished; a retired record
    (<wo>.retired.json, written by wo-retire and by retire_request's callers: folder-remove, join, zit, abandoned
    folders) exists -> finished; otherwise (landed only, no record, or a team with no root) not finished. A landed
    record alone does not finish a work order: nothing on it names the published change it went out in. A landed or
    retired record that exists but cannot be read, is not valid JSON or does not hold a dict -> not finished, whatever
    the other record says: a record we cannot read keeps the branch."""
    root = getattr(t, "root", None)
    if not root:
        return lambda ref: False
    records = host.Path(root) / "land" / "wo"

    def readable(p):
        """The record at p as a dict, or None when it cannot be read, is not valid JSON or is not a dict."""
        try:
            r = host.load_json(p, None)
        except (OSError, ValueError):
            return None
        return r if isinstance(r, dict) else None

    def finished(ref):
        wo = ref.rsplit("/", 1)[-1]
        live, landed, retired = (records / f"{wo}{s}" for s in (".json", ".landed.json", ".retired.json"))
        if live.exists():
            return False
        if any((r := readable(p)) is None or r.get("held") for p in (landed, retired) if p.exists()):
            return False
        return retired.exists()
    return finished
