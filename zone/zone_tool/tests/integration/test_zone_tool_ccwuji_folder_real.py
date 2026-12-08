import os
import subprocess

import codeteam_jj
import pytest

from zone_tool.ccjin_widen_call import _request, ccjin_widen_call
from zone_tool.commit_state import commit_state
from zone_tool.stale_folder import stale_folder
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


def test_stale_folder(wuji_request):
    assert stale_folder(wuji_request.folder, os.environ) is None


def test_ccjin_widen_call(wuji_request):
    folder = wuji_request.folder
    before = subprocess.run(["git", "sparse-checkout", "list"], cwd=folder, env=wuji_request.env,
                            check=True, capture_output=True, text=True).stdout
    calls = []
    answer = {"result": "recorded"}

    def call(root, words):
        calls.append((root, words))
        return answer

    assert codeteam_jj.history() == "ccwuji"
    assert _request(folder) is False
    assert ccjin_widen_call(call, folder)(folder, ["run", "pkg-test"]) == answer
    assert calls == [(folder, ["run", "pkg-test"])]
    assert subprocess.run(["git", "sparse-checkout", "list"], cwd=folder, env=wuji_request.env,
                          check=True, capture_output=True, text=True).stdout == before
    assert not (folder / ".jj").exists()


def test_widen_once(wuji_request, monkeypatch):
    calls = []
    monkeypatch.setattr(widen_once, "jj_widen_request", lambda root, env: calls.append((root, env)))
    widen_once.widen_once(wuji_request.folder, wuji_request.env)
    assert calls == [(wuji_request.folder, wuji_request.env)]
