from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def function_ranges(team: Team, folder: Path, path: str, line: int) -> list[tuple[str, int, int]] | None:
    """The innermost function or method of `path` enclosing `line` in the CodeGraph index of folder, or of team.repo
    when folder has no .codegraph (the repo's index is read with the same relative paths), as
    [(name, first line, last line)]: of the enclosing ones, the latest start, and on a tie the earliest end. [] when
    none encloses it. The index is read directly: the file's symbol listing (`node --symbols-only`) and `callees -j`
    give start lines only, and `query -j`, which has end lines, is a fuzzy name search, one call per function.
    None when the chosen index cannot answer: its .codegraph is a symlink, the database is not a file, the read fails,
    or the index has no node for `path`. A .codegraph present in folder but unusable never falls through to the
    repo's."""
    index = _index_root(team, folder) / ".codegraph"
    db = index / "codegraph.db"
    if index.is_symlink() or not db.is_file():
        return None
    try:
        connection = host.sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        try:
            rows = list(connection.execute("SELECT kind, name, start_line, end_line FROM nodes WHERE file_path = ?",
                                           (path,)))
        finally:
            connection.close()
    except (host.sqlite3.Error, OSError):
        return None
    if not rows:
        return None
    enclosing = [(start, -end, name) for kind, name, start, end in rows
                 if kind in ("function", "method") and start <= line <= end]
    if not enclosing:
        return []
    start, end, name = max(enclosing)
    return [(name, start, -end)]


def _index_root(team: Team, folder: Path) -> Path:
    """folder when folder/.codegraph is present (a symlink, broken or not, counts), otherwise team.repo; team is read
    only in the second case."""
    index = folder / ".codegraph"
    return folder if index.is_symlink() or index.exists() else team.repo
