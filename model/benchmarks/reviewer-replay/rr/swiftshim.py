"""The `swift` placed first on a run's PATH.

SwiftPM compiles each package manifest under its own `sandbox-exec`, and sandbox-exec cannot apply a profile inside
a process that already runs under one: inside the run's sandbox (rr/sandbox.py) every `swift build` fails at the
manifest. The shim adds `--disable-sandbox` to build, test, run and package, and passes every other call (`swift
--version` among them) to the real swift unchanged. The run's own sandbox still bounds everything the
build does.

The run's network is closed, so the same four subcommands also get `--cache-path "$HOME/swiftpm-cache"`: SwiftPM
resolves third-party packages from the run's copy of the machine's SwiftPM repository cache, which rr/swiftpmcache.py
puts there (with the ~/.gitconfig that sends each package URL to its copy). $HOME is expanded when the shim runs, so
it is the run's HOME (rr/setup.run_env), and the text holds no per-run path.

SWIFT_SHIM is a harness text in the fingerprint (rr/fingerprint.harness_texts), hashed as the template, with @REAL@
unfilled, so the fingerprint does not depend on where swift is installed.
"""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

from . import setup as S

# Byte for byte round 1's shim (Designer-Model's live run.py; sha256 e13cd75c35aa..., 646 bytes, pinned by
# tests/test_swiftshim.py), so its hash among the fingerprint's harness texts is round 1's; round-2 fingerprints
# differ from round 1's anyway, through the profile template (rr/fingerprint.harness_texts). `real=@REAL@` is
# unquoted in that text: install refuses a path the unquoted assignment could not hold, rather than quoting it here
# and breaking that parity.
SWIFT_SHIM = """#!/bin/sh
# reviewer-replay swift shim: SwiftPM sandboxes manifest compiles with sandbox-exec, which cannot nest inside the
# run's sandbox; build, test, run and package get --disable-sandbox, anything else passes through. The network is
# closed, so SwiftPM resolves third-party packages from a copy of the machine's SwiftPM repository cache in the run's
# HOME (--cache-path).
real=@REAL@
case "$1" in
  build|test|run) sub=$1; shift; exec "$real" "$sub" --disable-sandbox --cache-path "$HOME/swiftpm-cache" "$@";;
  package) shift; exec "$real" package --disable-sandbox --cache-path "$HOME/swiftpm-cache" "$@";;
  *) exec "$real" "$@";;
esac
"""

# The characters a path may hold to stand unquoted after `real=` in /bin/sh: no space, quote, `$`, glob or other
# shell-special character.
_PLAIN_PATH = re.compile(r"[A-Za-z0-9/._+-]+")
# The real swift when none is on the run's PATH (round 1's fallback): the Xcode command-line stub, which finds the
# selected toolchain through xcrun.
DEFAULT_REAL = "/usr/bin/swift"


def real_swift(path: str) -> str:
    """The swift the shim wraps for a run whose PATH is `path`: the first `swift` on it, DEFAULT_REAL when none.
    ValueError when that path is relative or holds a character outside [A-Za-z0-9/._+-]."""
    real = shutil.which("swift", path=path) or DEFAULT_REAL
    # Absolute too: a relative PATH entry would make the shim's target depend on the folder it is run from.
    if not real.startswith("/") or not _PLAIN_PATH.fullmatch(real):
        raise ValueError(f"swift path not usable unquoted in the shim: {real!r}")
    return real


def install(root: Path, env: dict) -> Path:
    """Write the shim to <root>/shim/swift (mode 0755) for real_swift(env["PATH"]),
    and put <root>/shim first on env["PATH"]. Returns the shim's path. ValueError when that swift's path is relative
    or holds a character outside [A-Za-z0-9/._+-]; S.SetupError from S.safe_write when the shim cannot be written
    new under `root`."""
    root = Path(root)
    old_path = env.get("PATH", "")
    real = real_swift(old_path)
    shim_dir = root / "shim"
    shim = shim_dir / "swift"
    S.safe_write(shim, SWIFT_SHIM.replace("@REAL@", real).encode(), root)
    os.chmod(shim, 0o755)
    env["PATH"] = f"{shim_dir}:{old_path}"
    return shim
