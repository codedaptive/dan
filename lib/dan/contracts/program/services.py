"""Probe launchd directly so an adapter failure cannot turn into a skipped test."""
import os
import plistlib
import shutil
import subprocess
from uuid import uuid4

import pytest


def require_domain():
    if not shutil.which("launchctl"):
        pytest.skip("launchctl is absent")
    probe = subprocess.run(["launchctl", "print", f"gui/{os.getuid()}"], capture_output=True, check=False)
    if probe.returncode:
        pytest.skip(f"GUI launchd domain unavailable: {probe.stderr.decode()}")


def require_bootstrap(folder):
    name = f"org.example.dan-probe-{uuid4().hex}"
    path = folder / f"{name}.plist"
    path.write_bytes(plistlib.dumps({"Label": name, "ProgramArguments": ["/usr/bin/true"]}))
    target = f"gui/{os.getuid()}"
    result = subprocess.run(["launchctl", "bootstrap", target, path], capture_output=True, text=True, check=False)
    if result.returncode:
        pytest.skip(f"launchctl bootstrap unavailable: {result.stderr.strip()}")
    subprocess.run(["launchctl", "bootout", f"{target}/{name}"], check=True)
