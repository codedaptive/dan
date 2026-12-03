"""Runner output redirected to a file is visible before the runner exits."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

ROOT = Path(__file__).resolve().parents[3]

DRIVER = '''
import importlib.machinery
import importlib.util
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

loader = importlib.machinery.SourceFileLoader("land_live_stdout", sys.argv[1])
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

cl.Team.notify = lambda *args: None
cl.drive_buildq_restart = lambda team: None
cl.runner_restart = lambda *args: False
cl.queue_idle_poll = lambda team: None
cl.queue_maintenance = lambda *args: (0, 0)
cl.positions_hold = lambda team: False
cl.jj_config = lambda team: team.dir / "jj-config.toml"
cl.codeteam_jj.squash_out = lambda *args, **kwargs: None
cl.codeteam_jj.move_zones = lambda *args, **kwargs: {
    "zone/web": cl.codeteam_jj.ZoneMove("later", {}, None, None, None)
}

saves = []

def hold_after_print(*args):
    # the first save is move_zones_onto's record before the moves; the later ones follow a move
    saves.append(args)
    if len(saves) == 1:
        return
    print("after-move", file=sys.stderr, flush=True)
    sys.stdin.readline()

cl.save_record = hold_after_print
cl.main([sys.argv[2], "queue-run", "--once"])
'''


def test_queue_run_move_line_is_visible_before_exit(tmp_path):
    team = tmp_path / "team"
    (team / "land").mkdir(parents=True)
    (team / "zwt" / "web").mkdir(parents=True)
    (team / "land" / "v55-moves.json").write_text(json.dumps({"web": "requests"}))
    manifest = tmp_path / "throwaway.toml"
    manifest.write_text(
        f"repo = {json.dumps(str(tmp_path / 'repo'))}\n"
        f"worktree_root = {json.dumps(str(team))}\n"
        "[land]\nv55 = true\n"
    )
    driver = tmp_path / "driver.py"
    driver.write_text(DRIVER)
    output = tmp_path / "queue-run.log"
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "HERDR_", "GIT_", "JJ_"))
           and key != "PYTHONUNBUFFERED"}
    env["CODETEAM_QUEUE_DIR"] = str(tmp_path / "queue")
    env["SSH_AUTH_SOCK"] = str(tmp_path / "ssh.sock")

    with output.open("wb") as stdout:
        child = subprocess.Popen(
            [sys.executable, str(driver), str(ROOT / "bin" / "codeteam-land"), str(manifest)],
            stdin=subprocess.PIPE, stdout=stdout, stderr=subprocess.PIPE, env=env,
        )
        try:
            marker = child.stderr.readline()
            assert marker == b"after-move\n", marker
            assert child.poll() is None
            assert "zone/web: not moved: its ZIT lock is held; it moves at a later pass" in output.read_text()
        finally:
            child.terminate()
            child.wait()
            child.stdin.close()
            child.stderr.close()
