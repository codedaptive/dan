# codechi:test rit
import subprocess

import pytest
from dan.program.mirror import SWEEP_BRANCHES

pytestmark = pytest.mark.program


def test_mirror_job(tmp_path):
    calls = tmp_path / "calls.txt"
    tools = tmp_path / "tools"
    tools.mkdir()
    for name in ("git", "codeteam"):
        tool = tools / name
        tool.write_text(f'#!/bin/sh\nprintf "%s\\n" "{name} $*" >> "$CALLS"\n')
        tool.chmod(0o755)
    env = {"PATH": f"{tools}:/usr/bin:/bin", "CALLS": str(calls), "CT_V1": str(tools / "codeteam"),
           "CT_MANIFEST": "/m.toml"}
    result = subprocess.run(["/bin/sh", "-c", SWEEP_BRANCHES, "backup"], env=env)
    assert result.returncode == 0
    assert calls.read_text().splitlines() == ["codeteam sweep-branches /m.toml"]
