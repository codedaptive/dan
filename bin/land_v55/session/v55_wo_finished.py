from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def v55_wo_finished(t):
    """finished(ref) for branch_leftovers under [land] v55: whether the work order a wo ref names (its last path part)
    is finished by the landing tool's records of it, never by git. In order: a live record <root>/land/wo/<wo>.json
    -> not finished; a truthy "held" on <wo>.landed.json or <wo>.retired.json -> not finished; a landed or retired
    record that exists but cannot be read, is not valid JSON or does not hold a dict -> not finished: a record we
    cannot read keeps the branch. Otherwise it is finished when its name is exactly one of the names in a published
    row's wos (published_wos, read once per call of this function), or when its retired record (written by wo-retire
    and by retire_request's callers: folder-remove, join, zit) says its work joined onto its zone: a retired record
    with no "joined" key and removed_by "abandoned" or "folder-remove" was given up, its work never joined onto its
    zone, and finishes nothing; else (landed only, no record, or a team with no root) not finished. Gaps: a work
    order whose commits went out under its feature's name (v5.4's accept path, `Request: <feature>`, which the code
    does not gate under v5.5) is not matched; a feature or fixes tag on a work order's record (tag_wo, set by land
    and wo-tag) finishes nothing; a published row with no wos key or an empty list finishes nothing; an unreadable
    published file or line finishes nothing; a kept gone-workspace folder's retired record (retire_gone_workspace:
    retired_reason, no removed_by) and wo-retire's record carry no marker, so they finish even when given up."""
    root = getattr(t, "root", None)
    if not root:
        return lambda ref: False
    records = host.Path(root) / "land" / "wo"
    published = host.published_wos(t)

    def readable(p):
        """The record at p as a dict, or None when it cannot be read, is not valid JSON or is not a dict."""
        try:
            r = host.load_json(p, None)
        except (OSError, ValueError):
            return None
        return r if isinstance(r, dict) else None

    def given_up(r):
        """Whether retired record r was given up: no "joined" key, and removed by finish_ended_folders (abandoned: no
        own commits, no changes) or by folder-remove."""
        return "joined" not in r and r.get("removed_by") in ("abandoned", "folder-remove")

    def finished(ref):
        wo = ref.rsplit("/", 1)[-1]
        live, landed, retired = (records / f"{wo}{s}" for s in (".json", ".landed.json", ".retired.json"))
        if live.exists():
            return False
        read = {p: readable(p) for p in (landed, retired) if p.exists()}
        if any(r is None or r.get("held") for r in read.values()):
            return False
        return wo in published or (retired in read and not given_up(read[retired]))
    return finished
