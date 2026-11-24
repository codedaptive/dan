from __future__ import annotations

import importlib.util

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs

# The publish log's file name is the landing tool's own (land_files.py reads no host), loaded by path once per bind.
_spec = importlib.util.spec_from_file_location("land_v55_land_files", host.TOOL_DIR / "bin" / "land_v55" / "land_files.py")
_land_files = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_land_files)


def v55_wo_finished(t):
    """finished(ref) for branch_leftovers under [land] v55: whether the work order a wo ref names (its last path part)
    is finished by the landing tool's record of it in <root>/land/wo, never by git. In order: a live record <wo>.json
    -> not finished; any of <wo>.json, <wo>.landed.json, <wo>.retired.json with a truthy "held" -> not finished;
    <wo>.retired.json exists -> finished; a <wo>.landed.json whose change_id is the change_id of a row of the publish
    log (<root>/land/v55-published.jsonl) -> finished; otherwise, and for a team with no root, not
    finished. The publish log is read once, here."""
    root = getattr(t, "root", None)
    if not root:
        return lambda ref: False
    land = host.Path(root) / "land"
    log = land / _land_files.PUBLISHED_FILE
    published = ({host.json.loads(l).get("change_id") for l in log.read_text().splitlines() if l.strip()}
                 if log.is_file() else set())
    published.discard(None)

    def finished(ref):
        wo = ref.rsplit("/", 1)[-1]
        live, landed, retired = (land / "wo" / f"{wo}{s}" for s in (".json", ".landed.json", ".retired.json"))
        if live.exists():
            return False
        records = {p: host.load_json(p, None) for p in (landed, retired)}
        if any((r or {}).get("held") for r in records.values()):
            return False
        if retired.exists():
            return True
        return (records[landed] or {}).get("change_id") in published
    return finished
