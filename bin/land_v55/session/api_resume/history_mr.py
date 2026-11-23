from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def history_mr(t) -> bool:
    """The team keeps history with Mortar: its manifest's `[land] history` is "mr", read through shared's
    codeteam_jj.codeteam_jj_history, which raises JjError on a value other than "jj" or "mr"."""
    if str(host.TOOL_DIR / "share") not in host.sys.path:
        host.sys.path.insert(0, str(host.TOOL_DIR / "share"))
    import codeteam_jj
    return codeteam_jj.codeteam_jj_history({"CODETEAM_MANIFEST": str(t.manifest)}) == "mr"
