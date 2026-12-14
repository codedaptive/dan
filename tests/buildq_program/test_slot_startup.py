"""The slot client is on every build tool's PATH, including under macOS Python 3.9."""
import os
import pwd
import subprocess
from pathlib import Path
from statistics import median

import pytest

ROOT = Path(__file__).resolve().parents[2]
PYTHON = "/usr/bin/python3"
SLOT = ROOT / "bin/codeteam-slot"


@pytest.fixture
def caller(tmp_path):
    return dict(HOME=str(tmp_path), PATH=f"{tmp_path}:/usr/bin:/bin", CODETEAM_MANIFEST="",
                CODETEAM_QUEUE_DIR=str(tmp_path / "queue"), TMPDIR=str(tmp_path))


@pytest.mark.parametrize("name,flag", [("cargo", "--version"), ("swift", "--version"), ("xcodebuild", "-version")])
def test_ungated_system_python(tmp_path, caller, name, flag):
    tool = tmp_path / name
    tool.write_text('#!/bin/sh\nprintf "%s\\n" "$0" "$@" "${CODETEAM_SLOT_HELD-unset}"\nexit 17\n')
    tool.chmod(0o700)
    # A successful tool alone would miss a version probe followed by re-exec under Homebrew.
    (tmp_path / "sitecustomize.py").write_text(
        # Capture Python stderr after Apple's xcrun launcher has emitted any host diagnostics.
        'import os, sys\n'
        'sys.stderr = open(os.path.join(os.environ["HOME"], "client.err"), "a", buffering=1)\n'
        'def audit(event, args):\n'
        '    if event in ("os.exec", "subprocess.Popen"):\n'
        '        print(event, args[0], file=sys.stderr)\n'
        'sys.addaudithook(audit)\n')
    result = subprocess.run([PYTHON, SLOT, name, flag], env=dict(caller, PYTHONPATH=str(tmp_path)),
                            cwd=tmp_path, text=True, capture_output=True)
    assert (result.returncode, result.stdout) == (17, f"{tool}\n{flag}\nunset\n")
    expected = "subprocess.Popen git\n" if name == "cargo" else ""
    assert (tmp_path / "client.err").read_text() == expected + f"os.exec {tool}\n"
    assert not (tmp_path / "queue").exists()


def test_deleted_cwd(tmp_path, caller):
    gone = tmp_path / "gone"
    gone.mkdir()
    (tmp_path / "cargo").symlink_to("/bin/echo")
    result = subprocess.run(["/bin/sh", "-c", 'rmdir "$PWD" && exec "$@"', "sh",
                             PYTHON, SLOT, "cargo", "--version"], cwd=gone, env=caller,
                            capture_output=True, text=True)
    assert not gone.exists()
    assert (result.returncode, result.stdout) == (0, "--version\n"), result.stderr
    assert "Traceback" not in result.stderr


def test_import_time(tmp_path, caller):
    # Main 272e58ae9 loaded these standard modules directly or via labels and pid_alive.
    # Time them on this host, omitting main's own Python files from its budget.
    baseline = ["-c", "import contextlib, fcntl, json, os, secrets, subprocess, sys, time, pathlib, "
                "plistlib, xml.parsers.expat, ctypes, ctypes.util, functools, struct"]
    (tmp_path / "cargo").symlink_to("/usr/bin/true")
    client = [SLOT, "cargo", "--version"]

    def measure(args):
        result = subprocess.run([PYTHON, "-X", "importtime", *args], env=caller, cwd=tmp_path,
                                capture_output=True, text=True, check=True)
        rows = [line.split("|") for line in result.stderr.splitlines()
                if line.startswith("import time:") and "self [us]" not in line]
        modules = {row[2].strip() for row in rows}
        if args is client:
            assert "dan.buildq.slot.client" in modules
            assert not modules.intersection({"buildq.wiring", "dan.adapters.panes", "codeteam_hang", "dan.timefmt.hang",
                                             "pty", "termios", "ctypes", "tomllib", "dan.buildq.queue"})
        else:
            assert "ctypes.util" in modules
        return sum(int(row[0].split(":")[1]) for row in rows)

    # Alternate order to share cache effects, and use medians to ignore scheduler outliers.
    samples = [[], []]
    for i in range(11):
        for j in (i % 2, 1 - i % 2):
            samples[j].append(measure((client, baseline)[j]))
    assert median(samples[0]) <= median(samples[1]), samples


def test_named_home_expansion(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "bin"))
    monkeypatch.syspath_prepend(str(ROOT / "share"))
    from buildq.slot.wiring import LocalSlot
    from buildq.wiring import local_ports

    account = pwd.getpwuid(os.getuid())
    for ports in (LocalSlot(ROOT), local_ports(ROOT)):
        for name in ("queue", "launch", "queue.toml"):
            assert ports.expand(f"~{account.pw_name}/{name}") == Path(account.pw_dir) / name
        assert ports.expand("~no-such-dan-account/q") == Path("~no-such-dan-account/q")
