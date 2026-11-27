"""jj_widen_request: widen a request folder (a jj one, or a git one under history "mr") to its manifest's current
sparse paths (codeteam-land folder-widen), best effort, for zone-tool's check and job submit (which put share/ on
sys.path)."""

from collections.abc import Mapping
from pathlib import Path
import subprocess
import sys

# A widen still running after 60 s is killed: it only adds sparse paths, and the check or run must still go ahead.
LAND_DEADLINE = 60


def _skipped(root, environ: Mapping[str, str]) -> bool:
    """True when no widen runs: CODETEAM_MANIFEST is missing or empty, the landing gate is running
    (CODETEAM_LANDING=1), a build job is running (CODETEAM_BUILDQ_TICKET is set, even empty), or root has no .jj
    folder and either the manifest cannot be read or root is not a git folder (a .git entry) of a team whose
    `[land] history` is "mr"."""
    if (not environ.get("CODETEAM_MANIFEST") or environ.get("CODETEAM_LANDING") == "1"
            or "CODETEAM_BUILDQ_TICKET" in environ):
        return True
    if (Path(root) / ".jj").is_dir():
        return False
    # Imported here, not at the top: zone-tool loads this file for every command, and codeteam_jj loads the whole
    # layer, which only a root with no .jj folder needs.
    import codeteam_jj
    try:
        codeteam_jj.codeteam_jj_manifest(environ["CODETEAM_MANIFEST"])
    except codeteam_jj.JjError:
        # The widen is best effort: an unreadable manifest names no team to widen for, so nothing runs.
        return True
    return not (codeteam_jj.codeteam_jj_history(environ) == "mr" and (Path(root) / ".git").exists())


def _report_failure(result) -> None:
    """Print one stderr line for a failed widen: its exit code and, when there is one, the child's last non-blank
    stderr line."""
    last = next((line for line in reversed(result.stderr.splitlines()) if line.strip()), "")
    print(f"zone-tool: request folder not widened: exit {result.returncode}" + (f": {last}" if last else ""),
          file=sys.stderr)


def jj_widen_request(root, environ: Mapping[str, str], run=None) -> None:
    """Run `codeteam-land <manifest> folder-widen <folder name> --tree <root>` for the request folder at root.

    No call for a root with no .jj folder (unless the team's history is "mr" and root holds .git; a manifest that
    cannot be read means no call), with no CODETEAM_MANIFEST, under the landing gate (CODETEAM_LANDING=1) or inside
    a running build job (CODETEAM_BUILDQ_TICKET). The child's stdout is printed as is. A failed widen prints one
    stderr line and does not raise: the widen only adds root_files, deps entries, conftest.py files, the repo-local
    files its tests load and generated files, so a check that would have worked without it must still run. An
    unknown `[land] history` in the manifest of a root with no .jj folder is refused with JjError, not guessed."""
    if _skipped(root, environ):
        return
    # Before the try: an OSError resolving this file is not a widen failure, so the except below must not catch it.
    land = Path(__file__).resolve().parent.parent / "bin" / "codeteam-land"
    try:
        result = (run or subprocess.run)([str(land), environ["CODETEAM_MANIFEST"], "folder-widen", Path(root).name,
                                          "--tree", str(root)],
                                         capture_output=True, text=True, timeout=LAND_DEADLINE, env=dict(environ))
    except (subprocess.TimeoutExpired, OSError) as error:
        print(f"zone-tool: request folder not widened: {error}", file=sys.stderr)
        return
    if result.stdout:
        print(result.stdout, end="")
    if result.returncode:
        _report_failure(result)
