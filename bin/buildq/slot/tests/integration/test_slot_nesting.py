import json
from pathlib import Path
import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    "marker,value",
    [("CODETEAM_SLOT_HELD", "1"), ("CODETEAM_BUILDQ_TICKET", "ticket-1")],
)
@pytest.mark.parametrize(
    "tool,calls,expected",
    [
        ("cargo", [["build"], ["test"]], ["build", "test"]),
        ("swift", [["build", "-j", "2"], ["test", "-j", "2"]],
         ["build -j 2", "test -j 2"]),
        ("xcodebuild", [["-scheme", "S", "build", "-jobs", "2"],
                        ["-scheme", "S", "test", "-jobs", "2"]],
         ["-scheme S build -jobs 2", "-scheme S test -jobs 2"]),
    ],
    ids=["cargo", "swift", "xcodebuild"],
)
def test_nested_builds_use_parent_slot(tmp_path, marker, value, tool, calls, expected):
    stub = tmp_path / "stub"
    stub.mkdir()
    fake = stub / tool
    fake.write_text(
        '#!/bin/sh\nprintf "%s\\n" "$*" >> "$RECORD"\n'
        + ('/bin/ps -o command= -p "$PPID" >> "$PARENT_RECORD"\n' if tool == "xcodebuild" else "")
    )
    fake.chmod(0o755)
    queue = tmp_path / "queue"
    queue.mkdir()
    record = tmp_path / "record"
    parents = tmp_path / "parents"
    env = {
        "PATH": f"{stub}:{Path(sys.executable).parent}:/usr/bin:/bin",
        "HOME": str(tmp_path),
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
        "CODETEAM_QUEUE_DIR": str(queue),
        "RECORD": str(record),
        "PARENT_RECORD": str(parents),
        marker: value,
    }
    wrapper = Path(__file__).resolve().parents[4] / tool
    parent = (
        "import json, subprocess, sys; "
        "sys.exit(max(subprocess.run([sys.argv[1], *args]).returncode "
        "for args in json.loads(sys.argv[2])))"
    )
    result = subprocess.run(
        [sys.executable, "-c", parent, str(wrapper), json.dumps(calls)],
        cwd=tmp_path, env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert record.read_text().splitlines() == expected
    assert list(queue.glob("*.json")) == []
    if tool == "xcodebuild":
        commands = parents.read_text().splitlines()
        assert len(commands) == 2
        assert all("xcodebuild_watch.py" in command for command in commands)
