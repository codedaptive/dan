"""jj_widen_request: widen a request folder (a jj one, or a git one) to its manifest's current sparse paths
(codeteam-land folder-widen), best effort, for zone-tool's check and job submit (which put share/ on sys.path). For a
folder that keeps a widen record (a jj folder, or a ccwuji request folder: widen_state is not None) it runs only when
codeteam_jj.widen_needed says the folder may be missing paths and `folder-widen --check` does not say that nothing is
missing, and after a widen that succeeds it writes the record widen_needed compares (the request's own files, the
manifest's digest and the commit), as taken just before the widen ran. Any other git folder is widened on every
call."""

from collections.abc import Mapping
import json
from pathlib import Path
import subprocess
import sys


def _skipped(root, environ: Mapping[str, str]) -> bool:
    """True when no widen runs: CODETEAM_MANIFEST is missing or empty, the landing gate is running
    (CODETEAM_LANDING=1), a build job is running (CODETEAM_BUILDQ_TICKET is set, even empty), root has a .jj folder
    and codeteam_jj.widen_needed(root) is False, or root has no .jj folder and the manifest cannot be read, root is
    not a git folder (a .git entry), or root is a ccwuji request folder (codeteam_jj.widen_state is not None) and
    codeteam_jj.widen_needed(root) is False. A `[land] history` the layer refuses (any value but "ccwuji") raises
    its JjError for a root with no .jj folder."""
    if (not environ.get("CODETEAM_MANIFEST") or environ.get("CODETEAM_LANDING") == "1"
            or "CODETEAM_BUILDQ_TICKET" in environ):
        return True
    # Imported here, not at the top: zone-tool loads this file for every command, and codeteam_jj loads the whole
    # layer, which only a command that may widen needs.
    import codeteam_jj
    if (Path(root) / ".jj").is_dir():
        return not codeteam_jj.widen_needed(Path(root))
    try:
        codeteam_jj.codeteam_jj_manifest(codeteam_jj.codeteam_manifest_path(environ))
    except codeteam_jj.JjError:
        # The widen is best effort: an unreadable manifest names no team to widen for, so nothing runs.
        return True
    # Read for its refusal only: an unknown history is refused, not guessed.
    codeteam_jj.codeteam_jj_history(environ)
    if not (Path(root) / ".git").exists():
        return True
    return codeteam_jj.widen_state(Path(root)) is not None and not codeteam_jj.widen_needed(Path(root))


def _report_failure(result) -> None:
    """Print one stderr line for a failed widen: its exit code and, when there is one, the child's last non-blank
    stderr line."""
    last = next((line for line in reversed(result.stderr.splitlines()) if line.strip()), "")
    print(f"zone-tool: request folder not widened: exit {result.returncode}" + (f": {last}" if last else ""),
          file=sys.stderr)


def jj_widen_request(root, environ: Mapping[str, str], run=None) -> None:
    """Run `codeteam-land <manifest> folder-widen <folder name> --tree <root>` for the request folder at root.

    No call for a jj folder or a ccwuji request folder (codeteam_jj.widen_state is not None) that
    codeteam_jj.widen_needed says may not be missing paths, for a root with no .jj folder (unless root holds .git; a
    manifest that cannot be read means no call), with no CODETEAM_MANIFEST, under the landing gate
    (CODETEAM_LANDING=1) or inside a running build job (CODETEAM_BUILDQ_TICKET). For a jj folder or a ccwuji request
    folder, _paths_missing runs `folder-widen --check` first, and when it says nothing is missing there is no widen
    and no record is written; any other git folder goes straight to the widen. The widen child's stdout is printed as
    is. A failed widen prints one stderr line and does not raise: the widen only adds root_files, deps entries,
    conftest.py files, the repo-local files its tests load and generated files, so a check that would have worked
    without it must still run. An unknown `[land] history` in the manifest of a root with no .jj folder is refused
    with JjError, not guessed. codeteam_jj.widen_state is taken after the check and just before the widen child
    runs, and after a widen that exits 0 _record_widen writes it. The manifest argument is
    codeteam_jj.codeteam_manifest_path's value (CODETEAM_MANIFEST with ~ expanded): a child process never expands
    it."""
    if _skipped(root, environ):
        return
    # Before the try: an OSError resolving this file is not a widen failure, so the except below must not catch it.
    land = Path(__file__).resolve().parent.parent / "bin" / "codeteam-land"
    # Imported here, as in _skipped.
    import codeteam_jj
    manifest = codeteam_jj.codeteam_manifest_path(environ)
    recorded = (Path(root) / ".jj").is_dir() or codeteam_jj.widen_state(Path(root)) is not None
    if recorded and not _paths_missing(land, manifest, root, environ, run):
        return
    # Taken after the check and before the widen child: a manifest or tree change made while the widen runs is not one
    # it saw, so it must not be recorded as widened.
    state = codeteam_jj.widen_state(root)
    try:
        result = (run or subprocess.run)([str(land), manifest, "folder-widen", Path(root).name, "--tree", str(root)],
                                         capture_output=True, text=True, env=dict(environ))
    except OSError as error:
        print(f"zone-tool: request folder not widened: {error}", file=sys.stderr)
        return
    if result.stdout:
        print(result.stdout, end="")
    if result.returncode:
        _report_failure(result)
        return
    _record_widen(state)


def _paths_missing(land: Path, manifest: str, root, environ: Mapping[str, str], run) -> bool:
    """False only when `codeteam-land <manifest> folder-widen <folder name> --tree <root> --check` exits 0 (nothing
    missing). Exit 1 (paths missing), any other exit (could not check, including a land that refuses --check) and an
    OSError starting it all give True, so a needed widen is never skipped. Prints nothing.

    No record is written on exit 0: the record does not cover the files on the folder's disk outside its sparse set
    that land's target includes (in no commit), so a record written on this answer could make widen_needed skip a
    later widen that a new such file makes needed."""
    try:
        result = (run or subprocess.run)([str(land), manifest, "folder-widen", Path(root).name, "--tree", str(root),
                                          "--check"],
                                         capture_output=True, text=True, env=dict(environ))
    except OSError:
        return True
    return result.returncode != 0


def _record_widen(state) -> None:
    """Write the record now that widen_state gave before the widen ran ({"own_files": [sorted paths], "manifest": its
    sha256 digest or None, "commit": the commit id}) at the path it names. Nothing is written when state is None (not
    a request folder) or its record now is None. A write that fails prints one stderr line and does not raise."""
    if state is None or state[1] is None:
        return
    record, now = state
    try:
        record.write_text(json.dumps(now))
    except OSError as error:
        print(f"zone-tool: widen record not written: {error}", file=sys.stderr)
