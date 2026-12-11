import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import codeteam_jj_widen_request
import pytest
from zone_tool.commit_state import commit_state
import zone_tool.widen_once as widen_once


@pytest.mark.parametrize("case,clean", [
    ("cut", True),
    ("edited", False),
    ("saved", True),
    ("untracked", False),
    ("snapshot", True),
])
def test_commit_state(wuji_request, case, clean):
    folder = wuji_request.folder
    git = lambda *args: subprocess.run(["git", *args], cwd=folder, env=wuji_request.env, check=True,
                                       capture_output=True, text=True).stdout.strip()
    base = git("rev-parse", "HEAD")
    if case in ("edited", "saved"):
        (folder / "pkg/a.py").write_text("value = 2\n")
    if case == "saved":
        wuji_request.wuji("save", "edit a", cwd=folder)
    if case == "untracked":
        (folder / "pkg/new.py").write_text("new = True\n")
    if case == "snapshot":
        wuji_request.wuji("snapshot", "--actor", "t", cwd=folder)
    head = git("rev-parse", "HEAD")
    assert (head != base) is (case == "saved")
    assert commit_state(folder) == (head, clean)


@pytest.mark.parametrize("case,expected", [
    ("matching", 0),
    ("own-file", 1),
    ("manifest", 1),
    ("commit", 1),
])
def test_widen_once(wuji_request, monkeypatch, case, expected):
    folder = wuji_request.folder
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=folder, env=wuji_request.env,
                          check=True, capture_output=True, text=True).stdout.strip()
    land = folder.parents[2] / "land/wo/r1.json"
    land.parent.mkdir(parents=True)
    land.write_text(json.dumps({"base": base}))
    env = dict(wuji_request.env)
    for key in ("CODETEAM_BUILDQ_TICKET", "CODETEAM_LANDING"):
        env.pop(key, None)
        monkeypatch.delenv(key, raising=False)
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return SimpleNamespace(returncode=1 if argv[-1] == "--check" else 0, stdout="", stderr="")

    monkeypatch.setattr(codeteam_jj_widen_request, "subprocess", SimpleNamespace(run=run))
    if case == "commit":
        (folder / "pkg/a.py").write_text("value = 2\n")
    widen_once.widen_once(folder, env)
    if case == "own-file":
        (folder / "pkg/new.py").write_text("new = True\n")
    elif case == "manifest":
        manifest = Path(env["CODETEAM_MANIFEST"])
        manifest.write_text(manifest.read_text() + "# changed\n")
    elif case == "commit":
        wuji_request.wuji("save", "edit a", cwd=folder)
    calls.clear()
    widen_once.widen_once(folder, env)
    assert len([argv for argv in calls if argv[-1] != "--check"]) == expected
    if case == "matching":
        assert calls == []
