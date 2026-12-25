# codechi:test zit
import fcntl
import json
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path

import pytest

from dan.testing.program_tools import tool_environment


@pytest.mark.parametrize("entry,argv,exit_code", [
    pytest.param("slot", ["ccjin", "prove"], 2, id="slot-jin-off"),
    pytest.param("buildq", ["--once"], 0, id="buildq-lock-held"),
    pytest.param("watchdog", [], 0, id="watchdog-no-teams"),
])
def test_door_entries(tmp_path, entry, argv, exit_code):
    repo = Path(__file__).resolve().parents[3]
    root = tmp_path / "tool"
    root.mkdir()
    queue = tmp_path / "queue"
    queue.mkdir()
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(tmp_path.resolve()))}\n[land]\njin = 0\n")
    env = {
        **tool_environment(tmp_path), "HOME": str(tmp_path), "TMPDIR": str(tmp_path),
        "CODETEAM_HOME": str(tmp_path), "CODETEAM_QUEUE_DIR": str(queue),
        "CODETEAM_MANIFEST": str(manifest), "PYTHONNOUSERSITE": "1",
        "PYTHONPYCACHEPREFIX": str(tmp_path / "pycache"),
    }
    code = (
        "import sys; from pathlib import Path; from importlib import import_module; "
        "sys.path.insert(0, sys.argv[1]); "
        "entry = getattr(import_module('buildq.entries.' + sys.argv[3]), sys.argv[3]); "
        "sys.exit(entry(Path(sys.argv[2]), sys.argv[4:]))"
    )
    with ExitStack() as stack:
        if entry == "buildq":
            lock = stack.enter_context((queue / ".runner.lock").open("w"))
            fcntl.flock(lock, fcntl.LOCK_EX)
        result = subprocess.run(
            [sys.executable, "-c", code, str(repo / "bin"), str(root), entry, *argv],
            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30,
        )
    assert result.returncode == exit_code, result.stderr
    if entry == "slot":
        assert len(result.stderr.splitlines()) == 1
        assert result.stderr.startswith("ccdan slot: ")
        assert list(queue.glob("*.json")) == []
    elif entry == "buildq":
        assert result.stderr == ""
        assert not (tmp_path / "queue-runner.json").exists()
    else:
        assert result.stderr == ""
        assert "free space unknown" in result.stdout
