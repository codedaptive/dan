from __future__ import annotations

from pathlib import Path

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def history_problem(manifest: Path) -> str | None:
    """Why the manifest at path manifest names a `[land] history` codeteam cannot run, or None for an absent or
    "ccwuji" history: shared's codeteam_jj_history reads it and refuses any other value, or a `land` that is not a
    table, with a JjError whose message is the answer."""
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    import codeteam_jj
    try:
        codeteam_jj.codeteam_jj_history({"CODETEAM_MANIFEST": str(manifest)})
    except codeteam_jj.JjError as error:
        return str(error)
    return None
