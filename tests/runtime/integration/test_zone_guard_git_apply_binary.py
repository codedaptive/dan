import importlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

import pytest


@pytest.fixture
def guard(monkeypatch, request):
    base = tempfile.TemporaryDirectory(prefix="zone-guard-", dir="/private/tmp")
    request.addfinalizer(base.cleanup)
    home = Path(base.name).resolve()
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "GIT_")):
            monkeypatch.delenv(key)
    monkeypatch.setenv("HOME", str(home))
    team = home / "devlop/team-x"
    wt = team / "workcrews/AKit/repo-AKit"
    team_json = team / "team/team.json"
    team_json.parent.mkdir(parents=True)
    team_json.write_text(json.dumps({"lanes": {
        "AKit": {"path": "packages/kits/AKit"},
        "BKit": {"path": "packages/kits/BKit"},
    }}))
    a = wt / "packages/kits/AKit/app"
    b = wt / "packages/kits/BKit/app"
    a.mkdir(parents=True)
    b.mkdir(parents=True)
    monkeypatch.setenv("CODETEAM_ZONE", "packages/kits/AKit")
    monkeypatch.setenv("CODETEAM_SESSION", "AKit")
    monkeypatch.setenv("CODETEAM_SWT", str(wt))
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "share/claude-hooks"))
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            monkeypatch.delitem(sys.modules, name)
    decide = importlib.import_module("zone_guard.decide").decide
    yield decide, home, a, b
    for name in list(sys.modules):
        if name == "zone_guard" or name.startswith("zone_guard.") or name in (
            "lane_walls", "lane_own_owns", "zone_guard_own_name"
        ):
            sys.modules.pop(name, None)


def _git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, timeout=30, capture_output=True).stdout


@pytest.mark.parametrize("zone,refused,quoted_tab", [
    pytest.param("BKit", True, False, id="other-zone-denied"),
    pytest.param("AKit", False, False, id="own-zone-allowed"),
    pytest.param("BKit", True, True, id="quoted-tab-other-zone-denied"),
])
def test_git_apply_binary_custom_prefixes(guard, zone, refused, quoted_tab):
    decide, home, a, b = guard
    repo = home / "patch-repo"
    repo.mkdir()
    _git(repo, "init")
    (repo / "blob.bin").write_bytes(b"\x00original binary\n")
    _git(repo, "add", "blob.bin")
    _git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "base")
    (repo / "blob.bin").write_bytes(b"\x00changed binary\n")
    patch = home / "binary.patch"
    patch.write_bytes(_git(repo, "diff", "--binary", "--src-prefix=old/", "--dst-prefix=new/"))
    lines = patch.read_bytes().splitlines()
    assert lines[0].startswith(b"diff --git old/")
    assert b"GIT binary patch" in lines
    assert not any(line.startswith((b"--- ", b"+++ ")) for line in lines)
    if quoted_tab:
        assert lines[0] == b"diff --git old/blob.bin new/blob.bin"
        patch.write_bytes(patch.read_bytes().replace(
            b"diff --git old/blob.bin new/blob.bin\n",
            b'diff --git "old/blob.bin"\t"new/blob.bin"\n', 1,
        ))

    target = b if zone == "BKit" else a
    (target / "blob.bin").write_bytes(b"\x00original binary\n")
    _git(home, "-C", str(target), "apply", "--check", str(patch))
    command = f"git -C {shlex.quote(str(target))} apply {shlex.quote(str(patch))}"
    result = decide("Bash", {"command": command}, str(a))
    if refused:
        assert result is not None
        assert str(b / "blob.bin") in result
    else:
        assert result is None
