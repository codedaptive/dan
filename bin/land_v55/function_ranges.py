from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def function_ranges(team: Team, folder: Path, path: str, line: int) -> list[tuple[str, int, int]] | None:
    """The innermost function or method of `path` enclosing `line` in the CodeGraph index under the root index_root
    picks, as [(name, first line, last line)]: of the enclosing ones, the latest start, and on a tie the earliest end.
    [] when none encloses it. The index is read directly: the file's symbol listing (`node --symbols-only`) and
    `callees -j` give start lines only, and `query -j`, which has end lines, is a fuzzy name search, one call per
    function.
    None when the chosen index cannot answer: its .codegraph is a symlink, its database is not a file or cannot be
    checked (host.os.path answers False on an error such as a permission denial), the read fails, or the index has
    no node for `path`."""
    index = host.index_root(team, folder) / ".codegraph"
    db = index / "codegraph.db"
    if host.os.path.islink(index) or not host.os.path.isfile(db):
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
