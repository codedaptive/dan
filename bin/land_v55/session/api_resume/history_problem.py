from __future__ import annotations

import tomllib
from pathlib import Path

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def history_problem(manifest: Path) -> str | None:
    """Why the manifest at path manifest names a `[land] history` codeteam cannot run, or None for an absent or
    "ccwuji" history. Shared's codeteam_jj_history validates it first, and its JjError message is the answer; an
    explicit "jj", which shared may still accept, is refused here in shared's form. Absent and explicit "jj" are told
    apart from the manifest's own TOML, never from the reader's answer, whose default for an absent key varies."""
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    import codeteam_jj
    try:
        codeteam_jj.codeteam_jj_history({"CODETEAM_MANIFEST": str(manifest)})
    except codeteam_jj.JjError as error:
        return str(error)
    # shared has already refused a `land` that is not a table, so .get on it is safe here.
    if tomllib.loads(Path(manifest).read_text()).get("land", {}).get("history") == "jj":
        return f"[land] history = 'jj' in {manifest}: codeteam knows only \"ccwuji\""
    return None
