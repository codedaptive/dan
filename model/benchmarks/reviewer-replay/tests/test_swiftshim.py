"""rr.swiftshim: the `swift` placed first on a run's PATH. SwiftPM compiles manifests under its own sandbox-exec,
which cannot nest inside the run's sandbox, so the shim adds --disable-sandbox to build, test, run and package (with
--cache-path "$HOME/swiftpm-cache", the run's copy of the SwiftPM repository cache) and passes anything else through
to the real swift.

No real swift runs here: integration cases run the installed shim under plain /bin/sh, outside any sandbox, with a
"real swift" stub that echoes its arguments.
"""
import hashlib
import os
import stat
import subprocess
from pathlib import Path

import pytest

from conftest import _integration_only
from rr import swiftshim as SS

# The shim text of round 1's (Designer-Model's live run.py), byte for byte, so its hash among the fingerprint's
# harness inputs is round 1's; round-2 fingerprints differ from round 1's anyway, through the profile template
# (rr/fingerprint.harness_texts).
LIVE_SHIM_SHA256 = "e13cd75c35aa63c2386b72de0bdd65554753b68658c12d372e8c27ce4a2afa25"
LIVE_SHIM_BYTES = 646


def _stub_swift(d: Path) -> Path:
    """An executable `swift` in d that prints its arguments on one line."""
    d.mkdir(parents=True)
    stub = d / "swift"
    stub.write_text('#!/bin/sh\necho "$@"\n')
    stub.chmod(0o755)
    return stub


@pytest.fixture
def installed(tmp_path):
    """The shim installed into tmp_path/root with the stub first on PATH: (root, env, shim path, stub path)."""
    stub = _stub_swift(tmp_path / "stub")
    root = tmp_path / "root"
    root.mkdir()
    env = {"PATH": f"{stub.parent}:/usr/bin:/bin"}
    shim = SS.install(root, env)
    return root, env, shim, stub


def test_shim_text_pinned_to_live_copy():
    # Proves the shim text is byte-identical to round 1's (Designer-Model's live run.py) (the fingerprint parity gate).
    data = SS.SWIFT_SHIM.encode()
    assert len(data) == LIVE_SHIM_BYTES
    assert hashlib.sha256(data).hexdigest() == LIVE_SHIM_SHA256
    assert "real=@REAL@" in SS.SWIFT_SHIM


def test_install_writes_executable_shim_first_on_path(installed):
    # Proves install writes root/shim/swift with mode 0755, the real swift's path filled in, and puts it first on PATH.
    root, env, shim, stub = installed
    assert shim == root / "shim" / "swift"
    assert stat.S_IMODE(os.stat(shim).st_mode) == 0o755
    assert shim.read_text() == SS.SWIFT_SHIM.replace("@REAL@", str(stub))
    assert env["PATH"] == f"{root / 'shim'}:{stub.parent}:/usr/bin:/bin"


@_integration_only
@pytest.mark.parametrize("args, want", [
    (["build", "-c", "release"], "build --disable-sandbox --cache-path {home}/swiftpm-cache -c release"),
    (["test"], "test --disable-sandbox --cache-path {home}/swiftpm-cache"),
    (["run", "x"], "run --disable-sandbox --cache-path {home}/swiftpm-cache x"),
    (["package", "resolve"], "package --disable-sandbox --cache-path {home}/swiftpm-cache resolve"),
    (["--version"], "--version"),
])
def test_shim_maps_subcommands(installed, tmp_path, args, want):
    # Proves the installed shim adds --disable-sandbox and the run HOME's SwiftPM cache to build, test, run and
    # package, and passes the rest through.
    _root, env, shim, _stub = installed
    home = tmp_path / "h"
    res = subprocess.run(["/bin/sh", str(shim), *args], capture_output=True, text=True, timeout=5,
                         env={**env, "HOME": str(home)})
    assert res.returncode == 0, res
    assert res.stdout == want.format(home=home) + "\n"


def test_install_refuses_real_path_with_space(tmp_path):
    # Proves install refuses a real swift whose path the shim's unquoted `real=` line could not hold.
    stub = _stub_swift(tmp_path / "st ub")
    root = tmp_path / "root"
    root.mkdir()
    with pytest.raises(ValueError):
        SS.install(root, {"PATH": f"{stub.parent}:/usr/bin:/bin"})
