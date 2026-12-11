from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def read_published_rows(t, zone: str | None = None) -> list[dict]:
    """The dict rows of the team's published log (<root>/land/PUBLISHED_FILE), in file order, for published_wos and
    published_times. With zone None every row counts; with a zone, only rows whose own zone field equals it. No root,
    or a log that is missing or cannot be read, gives []; a line that is not valid JSON (nesting too deep to parse
    included) or not a dict is skipped, while the other lines still count."""
    root = getattr(t, "root", None)
    if not root:
        return []
    try:
        text = (host.Path(root) / "land" / _published_file()).read_text()
    except (OSError, UnicodeDecodeError):
        return []
    rows = []
    for line in text.splitlines():
        try:
            row = host.json.loads(line)
        except (ValueError, RecursionError):
            continue
        if isinstance(row, dict) and (zone is None or row.get("zone") == zone):
            rows.append(row)
    return rows


def _published_file() -> str:
    """land's PUBLISHED_FILE, loaded by path: land_files is land's file, not one of session's FILES."""
    spec = host.importlib.util.spec_from_file_location(
        "land_files", host.TOOL_DIR / "bin" / "land_v55" / "land_files.py")
    module = host.importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.PUBLISHED_FILE
