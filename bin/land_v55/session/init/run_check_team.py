from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def run_check_team(t) -> int:
    """Run codeteam-check-team on the team's manifest (new-team.md step 11), its lines straight to the console, and
    return its exit code. Its FIX lines are what is left before unhalting; they never stop init."""
    return host.subprocess.run(
        [host.sys.executable, str(host.TOOL_DIR / "bin" / "codeteam-check-team"), str(t.manifest)]).returncode
