"""jj_folder_sparse: a folder's sparse paths, or None when they cannot be read, for zone-tool's clean check (which
puts share/ on sys.path)."""

from collections.abc import Mapping
import subprocess
from dan.model.errors import JjError

import codeteam_jj


def jj_folder_sparse(root, environ: Mapping[str, str], run=None) -> tuple[str, ...] | None:
    """Return the sparse paths of the ccwuji folder at root, read with `git sparse-checkout list`.

    None, with no call, when environ's team history is refused (codeteam_jj_history raises). None too when git fails
    or cannot be started."""
    run = run or subprocess.run
    try:
        # Read for its refusal only: a manifest it cannot read, or a history other than "ccwuji", raises JjError.
        codeteam_jj.codeteam_jj_history(environ)
        result = run([codeteam_jj.GIT, "sparse-checkout", "list"], cwd=str(root), capture_output=True, text=True,
                     stdin=subprocess.DEVNULL)
    except (JjError, OSError):
        return None
    if result.returncode:
        return None
    return tuple(line.strip().removesuffix("/") for line in result.stdout.splitlines() if line.strip())
