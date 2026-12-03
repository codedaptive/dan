"""Every build the landing tool runs or queues gets CARGO_INCREMENTAL=0, though the team's [env] and the
inherited environment say 1, and the landing changes neither (SPEC-cargo-incremental sections 1.3 and 1.4)."""
import importlib
import json
import os
import re
import shlex
import subprocess
import sys
from itertools import takewhile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_no_incremental")


def _workspace_add(cmd):
    return isinstance(cmd, list) and "workspace" in cmd and "add" in cmd


# The fake subprocess.run's stdout: the first matching row's output, else "".
OUTPUTS = [
    (lambda cmd: isinstance(cmd, list) and "--version" in cmd, "jj 0.47.1"),
    (_workspace_add, ""),
    (lambda cmd: isinstance(cmd, list) and "--no-graph" in cmd, "empty"),
    (lambda cmd: isinstance(cmd, list) and "status" in cmd and "--json" in cmd, '{"checks": [{"id": "test"}]}'),
    (lambda cmd: isinstance(cmd, list) and "codeteam-unit-key" in cmd, "CODETEAM-UNIT-KEY=key\n"),
    (lambda cmd: isinstance(cmd, list) and "--porcelain" in cmd, "M docs.md\n"),
    (lambda cmd: isinstance(cmd, str) and "land-check" in cmd, '{"hash":"abc","result":"pass"}'),
    (lambda cmd: isinstance(cmd, list) and "ssh" in cmd, '{"hash":"abc","result":"pass"}'),
]


# A path's own environment and files, set up before its run is watched.
SETUP = {
    "g4-ccjin": lambda tmp_path, monkeypatch, repo, **_: ((tmp_path / "ccjin").touch(mode=0o755),
        (repo / "pkg/jin.toml").write_text('[[check]]\nid = "pkg-zone"\nlevel = "zone"\n'),
        monkeypatch.setenv("PATH", str(tmp_path))),
    "validate": lambda monkeypatch, repo, **_: ((repo / "tests/validation").mkdir(parents=True),
                                                (repo / "tests/validation/drive.py").touch(), monkeypatch.chdir(repo)),
    "cut-stamp": lambda tmp_path, **_: (tmp_path / "config").touch(),
    "write-stamp": lambda team, repo, **_: team.save_wo({"wo": "stamp", "tree": str(repo)}),
}


def _exits(command, team):
    with pytest.raises(SystemExit):
        command(team, SimpleNamespace())


def _g7_run(team, steps):
    (team.dir / cl.LANDING_FILE).write_text(json.dumps({"g7": [{"step": s, "command": c} for s, c in steps]}))
    _exits(cl.cmd_g7_run, team)


def _tier(team, **extra):
    cl.run_land_check(team, {"host": "host", "path": "~/validation", "suite": "suite", "toolchain": [], **extra},
                      "abc", "validation")


# Each landing path, run as the landing tool runs it.
RUN = {
    "g4-zit": lambda team, repo, **_: cl.zit_passes(team, repo, "land"),
    "g4-ccjin": lambda team, repo, **_: cl.ccjin_zit(team, repo, "land"),
    "g7-steps": lambda team, **_: _g7_run(team, [("build", "build")]),
    "g7-check": lambda team, repo, **_: _g7_run(team, cl.g7_check_step(team, repo, ["land"])),
    "stage2": lambda team, repo, **_: cl.stage2_steps(team, {"wo": "order", "tree": str(repo)},
                                                      [("build", "build")], "unit"),
    "unit-keys": lambda team, repo, **_: cl.unit_step_keys(team, repo, "land"),
    "prepare": lambda team, repo, **_: cl.prepare(team, repo),
    "recheck": lambda team, repo, **_: cl.recheck_result(
        team, repo, {"M": "abc", "wo": "order", "overlapping": [], "zones": ["land"]}),
    "validate": lambda team, **_: _exits(cl.cmd_validate_suite, team),
    "local-tier": lambda team, **_: _tier(team, local=True, remote_env={"CARGO_INCREMENTAL": "1"}),
    "remote-tier": lambda team, **_: _tier(team),
    "cut-stamp": lambda tmp_path, team, repo, **_: cl.cut_publish_stamp(team, repo, tmp_path / "config", "abc",
                                                                         "stamp", []),
    "write-stamp": lambda team, **_: cl.write_stamp_commit(team, "stamp", "abc", [], "base"),
    "rebuild-docs": lambda tmp_path, team, repo, **_: cl.rebuild_landed_docs(team, {}, repo, tmp_path / "config"),
}


def _seen(cmd, kwargs):
    """The CARGO_INCREMENTAL a call's child sees: for a shell command (ssh's: its last word) an inline assignment
    leading it, after its `&&` if it has one, wins over the call's env (os.environ when it passed none)."""
    words = shlex.split(cmd if isinstance(cmd, str) else cmd[-1] if "ssh" in cmd else "")
    lead = takewhile(re.compile(r"[A-Za-z_]\w*=").match, words[words.index("&&") + 1:] if "&&" in words else words)
    return next((word.split("=", 1)[1] for word in lead if word.startswith("CARGO_INCREMENTAL=")),
                kwargs.get("env", os.environ).get("CARGO_INCREMENTAL"))


# Each path's builds: the subprocess calls whose CARGO_INCREMENTAL is checked.
SELECT = {
    "g4-zit": lambda cmd: isinstance(cmd, str) and "zone-test-one" in cmd,
    "g4-ccjin": lambda cmd: isinstance(cmd, list) and Path(cmd[0]).name == "ccjin",
    "g7-steps": lambda cmd: cmd == "build",
    "g7-check": lambda cmd: isinstance(cmd, str) and "g7-check" in cmd,
    "stage2": lambda cmd: cmd == "build",
    "unit-keys": lambda cmd: isinstance(cmd, list) and "codeteam-unit-key" in cmd,
    "prepare": lambda cmd: cmd == "prepare-command",
    "recheck": lambda cmd: isinstance(cmd, str) and "zone-tool" in cmd,
    "validate": lambda cmd: isinstance(cmd, str) and "zone-tool" in cmd,
    "local-tier": lambda cmd: "land-check" in str(cmd),
    "remote-tier": lambda cmd: "land-check" in str(cmd),
    "cut-stamp": lambda cmd: cmd == "docs-command",
    "write-stamp": lambda cmd: cmd == "docs-command",
    "rebuild-docs": lambda cmd: cmd == "docs-command",
}


@pytest.mark.parametrize("path", RUN)
def test_landing_subprocess_incremental(tmp_path, monkeypatch, path):
    repo, calls = tmp_path / "repo", []
    (repo / "pkg").mkdir(parents=True)
    (repo / ".jj").mkdir()
    (tmp_path / "team.toml").write_text(
        f'repo = "{repo}"\nworktree_root = "{tmp_path / "work"}"\n[[lanes]]\nname = "land"\npath = "pkg"\n'
        f'[env]\nCARGO_INCREMENTAL = "1"\nZONE_CHECK_CMD = "check-command"\nTMPDIR = "{tmp_path}/"\n'
        '[land]\nv55 = true\ncheck = "check-command"\ngates = ""\nprepare = "prepare-command"\n'
        '[land.docs]\nenabled = true\nafter = "docs-command"\n')
    monkeypatch.setenv("CARGO_INCREMENTAL", "1")
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    team = cl.Team(str(tmp_path / "team.toml"), create=True)
    SETUP.get(path, lambda **_: None)(tmp_path=tmp_path, monkeypatch=monkeypatch, team=team, repo=repo)
    before = dict(os.environ)

    def run(command, *args, **kwargs):
        calls.append((command, kwargs))
        if _workspace_add(command):
            Path(command[command.index("add") + 1]).mkdir(parents=True)
        output = next((out for matches, out in OUTPUTS if matches(command)), "")
        return SimpleNamespace(returncode=0, stdout=output if kwargs.get("text") else output.encode(), stderr="")

    def popen(command, *args, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(returncode=0, communicate=lambda: ("", None))

    with patch.object(subprocess, "run", side_effect=run), patch.object(subprocess, "Popen", side_effect=popen):
        RUN[path](tmp_path=tmp_path, monkeypatch=monkeypatch, team=team, repo=repo)
    values = [_seen(cmd, kwargs) for cmd, kwargs in calls if SELECT[path](cmd)]
    assert values and all(value == "0" for value in values)
    assert path != "g4-ccjin" or len(values) == 1
    assert team.m["env"]["CARGO_INCREMENTAL"] == "1"
    assert dict(os.environ) == before


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
