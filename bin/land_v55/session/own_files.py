from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in this folder's __init__.py before this file runs


def own_files(tree: str, record: dict) -> list[str] | None:
    """The sorted tree-relative paths request tree changed itself on jj history, read by shared's codeteam_own_files
    (share/codeteam_own_files.py owns the rule); None after printing why to stderr when shared refuses the record or
    the tree, or when jj cannot start or exits non-zero."""
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    import codeteam_own_files
    try:
        return codeteam_own_files.codeteam_own_files(
            tree, record, report=lambda reason: print(f"plan-check: {reason}", file=host.sys.stderr),
            run=host.subprocess.run)
    except OSError as error:
        print(f"plan-check: jj log could not run in {tree}: {error}", file=host.sys.stderr)
        return None
