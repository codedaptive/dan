from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def published_wos(t, zone: str | None = None) -> frozenset[str]:
    """Every name in the wos list of the rows of the team's published log (<root>/land/PUBLISHED_FILE), for
    v55_wo_finished and v55_req_finished. With zone None every row counts; with a zone, only rows whose own zone
    field equals it count, so a row with no zone or another zone names nothing. No root, or a log that is missing or
    cannot be read, names nothing; so does a line that is not valid JSON (nesting too deep to parse included), not a
    dict, or whose wos is missing or not a list, while the other lines still count. Only str entries count."""
    root = getattr(t, "root", None)
    if not root:
        return frozenset()
    try:
        text = (host.Path(root) / "land" / _published_file()).read_text()
    except (OSError, UnicodeDecodeError):
        return frozenset()
    return frozenset(name for line in text.splitlines() for name in _row_wos(line, zone) if isinstance(name, str))


def _row_wos(line: str, zone: str | None) -> list:
    """The wos list of one log line; empty when the line is not a JSON dict, its wos is missing or not a list, or
    zone is given and the row's zone field is not zone."""
    try:
        row = host.json.loads(line)
    except (ValueError, RecursionError):
        return []
    if not isinstance(row, dict) or (zone is not None and row.get("zone") != zone):
        return []
    wos = row.get("wos")
    return wos if isinstance(wos, list) else []


def _published_file() -> str:
    """land's PUBLISHED_FILE, loaded by path: land_files is land's file, not one of session's FILES."""
    spec = host.importlib.util.spec_from_file_location(
        "land_files", host.TOOL_DIR / "bin" / "land_v55" / "land_files.py")
    module = host.importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PUBLISHED_FILE
