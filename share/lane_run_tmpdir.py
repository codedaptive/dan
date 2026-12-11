"""A test-one run's own TMPDIR: a fresh folder under the caller's (else the system's), removed when the run ends.

`zone-tool test-one` (zone/zone_tool/cmd_test_one.py) runs its pytest and .sh children inside it. Side-by-side runs sharing one TMPDIR would share
pytest's $TMPDIR/pytest-of-<user>/pytest-current, and one run's cleanup would remove that folder while another run
still writes in it. With a folder per run, each pytest keeps its own pytest-of-<user> tree.
A build run outside test-one keeps the caller's TMPDIR, since SwiftPM's build-folder locks live there; a build a
test-one child starts gets the run's folder.
The prefix "zt-" is short because macOS caps a unix socket path at 104 bytes, and a socket made under TMPDIR must
still fit.
"""
import contextlib
import os
import shutil
import tempfile
from collections.abc import Iterator, Mapping


@contextlib.contextmanager
def lane_run_tmpdir(environ: Mapping[str, str]) -> Iterator[dict[str, str]]:
    """Yield a copy of environ whose TMPDIR is a fresh folder; remove the folder on leaving, error or not.

    The folder is made under environ's TMPDIR (read with ~ expanded) when that names an existing directory,
    else under
    tempfile.gettempdir(). environ itself is never changed.
    """
    caller = os.path.expanduser(environ.get("TMPDIR", ""))
    folder = tempfile.mkdtemp(prefix="zt-", dir=caller if caller and os.path.isdir(caller) else tempfile.gettempdir())
    try:
        yield {**environ, "TMPDIR": folder}
    finally:
        shutil.rmtree(folder, ignore_errors=True)
