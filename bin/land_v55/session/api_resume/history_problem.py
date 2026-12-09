from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def history_problem(t) -> str | None:
    """Shared's message when its codeteam_jj_history, given t's manifest path, refuses the manifest's `[land] history`
    (its JjError); else None. The value it reads is not compared here, so callers never import shared."""
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    import codeteam_jj
    try:
        codeteam_jj.codeteam_jj_history({"CODETEAM_MANIFEST": str(t.manifest)})
    except codeteam_jj.JjError as error:
        return str(error)
    return None
