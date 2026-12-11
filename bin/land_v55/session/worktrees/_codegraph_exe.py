from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def _codegraph_exe():
    """The codegraph CLI: CODETEAM_CODEGRAPH when set and non-empty, else the first codegraph on PATH. The override
    exists because bin/codeteam puts /opt/homebrew/bin first on PATH when it loads, so a test cannot shadow codegraph with a
    PATH stub; it is the same pattern as CODETEAM_CLAUDE_JSON and CODETEAM_WINDOWS."""
    return host.os.environ.get("CODETEAM_CODEGRAPH") or host.shutil.which("codegraph")
