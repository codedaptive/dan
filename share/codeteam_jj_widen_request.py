"""jj_widen_request: widen a jj request folder to its manifest's current sparse paths (codeteam-land folder-widen),
best effort, for zone-tool's check and job submit (which put share/ on sys.path)."""

from collections.abc import Mapping
from pathlib import Path
import subprocess
import sys

# A widen still running after 60 s is killed: it only adds sparse paths, and the check or run must still go ahead.
LAND_DEADLINE = 60


def _skipped(root, environ: Mapping[str, str]) -> bool:
    """True when no widen runs: root has no .jj folder, CODETEAM_MANIFEST is missing or empty, the landing gate is
    running (CODETEAM_LANDING=1), or a build job is running (CODETEAM_BUILDQ_TICKET is set, even empty)."""
    return (not (Path(root) / ".jj").is_dir() or not environ.get("CODETEAM_MANIFEST")
            or environ.get("CODETEAM_LANDING") == "1" or "CODETEAM_BUILDQ_TICKET" in environ)


def _report_failure(result) -> None:
    """Print one stderr line for a failed widen: its exit code and, when there is one, the child's last non-blank
    stderr line."""
    last = next((line for line in reversed(result.stderr.splitlines()) if line.strip()), "")
    print(f"zone-tool: request folder not widened: exit {result.returncode}" + (f": {last}" if last else ""),
          file=sys.stderr)


def jj_widen_request(root, environ: Mapping[str, str], run=None) -> None:
    """Run `codeteam-land <manifest> folder-widen <folder name> --tree <root>` for the jj folder at root.

    No call for a root with no .jj folder, with no CODETEAM_MANIFEST, under the landing gate (CODETEAM_LANDING=1)
    or inside a running build job (CODETEAM_BUILDQ_TICKET). The child's stdout is printed as is. A failure prints
    one stderr line and never raises: the widen only adds root_files and deps entries, so a check that would have
    worked without it must still run."""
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
