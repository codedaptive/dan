from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def history_ccwuji(t) -> bool:
    """Whether t's manifest says `[land] history = "ccwuji"`, read by shared's codeteam_jj_history given t's manifest
    path; a value shared refuses (its JjError) raises ValueError with shared's message, so callers never import
    shared."""
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    import codeteam_jj
    try:
        return codeteam_jj.codeteam_jj_history({"CODETEAM_MANIFEST": str(t.manifest)}) == "ccwuji"
    except codeteam_jj.JjError as error:
        raise ValueError(str(error)) from error
