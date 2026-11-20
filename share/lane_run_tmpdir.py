"""A test run's own TMPDIR: a fresh folder under the caller's (else the system's), removed when the run ends.

Side-by-side runs in one lane shared one TMPDIR, and so shared pytest's $TMPDIR/pytest-of-<user>/pytest-current:
one run's cleanup removed that folder while another run was still writing in it. Each run gets its own folder,
so each pytest keeps its own pytest-of-<user> tree. The prefix "zt-" is short because macOS caps a unix socket
path at 104 bytes, and a socket made under TMPDIR must still fit.
"""
import contextlib
import os
import shutil
import tempfile
from collections.abc import Iterator, Mapping


@contextlib.contextmanager
def lane_run_tmpdir(environ: Mapping[str, str]) -> Iterator[dict[str, str]]:
    """Yield a copy of environ whose TMPDIR is a fresh folder; remove the folder on leaving, error or not.

    The folder is made under environ's TMPDIR when that names an existing directory, else under
    tempfile.gettempdir(). environ itself is never changed.
    """
    caller = environ.get("TMPDIR", "")
    folder = tempfile.mkdtemp(prefix="zt-", dir=caller if caller and os.path.isdir(caller) else tempfile.gettempdir())
    try:
        yield {**environ, "TMPDIR": folder}
    finally:
        shutil.rmtree(folder, ignore_errors=True)
