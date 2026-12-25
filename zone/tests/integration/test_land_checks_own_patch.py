# codechi:test zit
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.proc import ProcAdapter
from dan.landing.checks.command import tool_check
from dan.landing.checks.git_lfs_missing import git_lfs_missing
from dan.landing.checks.context import tool_check_base
from dan.landing.checks.own_patch_hash import own_patch_hash
from dan.landing.folders.checks import carry_tool_check
from test_landing_sets_held import make_held_set_case


@pytest.mark.parametrize("filtered,installed,large,expected", [
    pytest.param(True, False, False, True, id="tracked-lfs"),
    pytest.param(False, False, False, False, id="no-lfs-attribute"),
    pytest.param(True, True, False, False, id="git-lfs-installed"),
    pytest.param(True, False, True, True, id="large-index"),
])
def test_git_lfs_missing(tmp_path, monkeypatch, filtered, installed, large, expected):
    for key in tuple(os.environ):
        if key.startswith("GIT_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitattributes").write_text("*.lfs filter=lfs\n" if filtered else "")
    subprocess.run(["git", "add", ".gitattributes"], cwd=tmp_path, check=True)
    blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=tmp_path,
                          input="", text=True, capture_output=True, check=True).stdout.strip()
    paths = [f"ordinary-tracked-file-number-{i:05}.txt" for i in range(2500)] if large else []
    paths.append("zzzz-deep-file.lfs")
    if large:
        assert sum(len(path.encode()) + 1 for path in paths) > 65536
    index = "".join(f"100644 {blob}\t{path}\n" for path in paths)
    subprocess.run(["git", "update-index", "--index-info"], cwd=tmp_path,
                   input=index, text=True, check=True)
    ports = SimpleNamespace(proc=ProcAdapter(), which=lambda name: "/usr/bin/git-lfs" if installed else None)
    assert git_lfs_missing(ports, tmp_path) is expected


@pytest.mark.parametrize("case,expected", [
    pytest.param("zone-moved-same-file", False, id="zone-moved-same-file"),
    pytest.param("zone-moved-other-file", True, id="zone-moved-other-file"),
    pytest.param("own-change-differs", False, id="own-change-differs"),
])
def test_carry_tool_check_own_patch(tmp_path, monkeypatch, capsys, case, expected):
    ports, team, git, _, app, _, wo, _ = make_held_set_case(
        tmp_path, monkeypatch, "lone_shared", Path(__file__).resolve().parents[3] / "bin")
    team.m["land"]["check_command"] = ["sh", "-c", "printf '{\"exit\":0,\"findings\":[]}'"]
    assert tool_check(ports, team, app, wo, []) == 0
    record = team.dir / "checks/OTHER.jsonl"
    original = json.loads(record.read_text().splitlines()[0])
    if case.startswith("zone-moved-"):
        zone = tmp_path / "zwt/app"
        path = "shared" if case == "zone-moved-same-file" else "other"
        content = "inserted\n" + (zone / "shared").read_text() if path == "shared" else "unrelated\n"
        (zone / path).write_text(content)
        git(zone, "add", path)
        git(zone, "commit", "-m", "zone move")
        git(app, "rebase", "zone/app")
    else:
        (app / "shared").write_text((app / "shared").read_text().replace("app change\n", "different change\n"))
        git(app, "add", "shared")
        git(app, "commit", "--amend", "--no-edit")
        assert own_patch_hash(ports, team, app, tool_check_base(ports, team, app)) != original["own_patch"]
    assert carry_tool_check(ports, team, team.wo(wo), original) is expected
    if case == "zone-moved-same-file":
        stderr = capsys.readouterr().err
        assert "tool-check not carried:" in stderr
        assert "shared" in stderr
    elif not expected:
        assert "tool-check not carried" not in capsys.readouterr().err
    rows = [json.loads(line) for line in record.read_text().splitlines()]
    assert original.get("own_patch")
    if expected:
        assert len(rows) == 2
        assert rows[1]["carried_from"] == original["tree"]
        assert rows[1]["own_patch"] == original["own_patch"]
        assert rows[1]["own_diff"] == original["own_diff"]
    else:
        assert len(rows) == 1
