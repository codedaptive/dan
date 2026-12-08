import json
import shutil
import subprocess
from pathlib import Path

import pytest

from zone_tool.ccjin_json import ccjin_json
from zone_tool.ccjin_widen_call import ccjin_widen_call


@pytest.mark.skipif(shutil.which("ccjin") is None, reason="ccjin is not on PATH")
def test_ccjin_widen_call(wuji_request, monkeypatch):
    folder = wuji_request.folder
    monkeypatch.setenv("ZONE_CCJIN", shutil.which("ccjin"))
    # codeteam_jj's seams require a team jj config file; ccwuji itself reads none.
    (wuji_request.repo.parent / "jj-config.toml").write_text("")
    monkeypatch.setenv("JJ_CONFIG", str(wuji_request.repo.parent / "jj-config.toml"))
    (folder / "jin.toml").write_text(
        '[[check]]\nid = "docs-test"\nkind = "command"\nlevel = "unit"\n'
        'covers = ["docs/"]\nrun = ["test", "-f", "docs/guide.md"]\n'
    )

    def git(*args):
        return subprocess.run(["git", *args], cwd=folder, env=wuji_request.env, check=True,
                              capture_output=True, text=True).stdout.strip()

    git("add", "jin.toml")  # ccjin reads only a tracked jin.toml

    before = git("sparse-checkout", "list").splitlines()
    git_dir = Path(git("rev-parse", "--absolute-git-dir"))
    assert not (folder / "docs/guide.md").exists()
    during = []

    def call(root, words):
        if words[0] == "run":
            during.append(git("sparse-checkout", "list").splitlines())
        return ccjin_json(root, words)

    answer = ccjin_widen_call(call, folder)(folder, ["run", "docs-test"])
    assert answer["exit"] == 0
    assert any(check["id"] == "docs-test" and check["verdict"] == "proven" for check in answer["checks"])
    assert any("docs" in paths for paths in during)
    assert git("sparse-checkout", "list").splitlines() == before
    assert not (folder / "docs/guide.md").exists()
    assert json.loads((git_dir / "wuji-folder.json").read_text())["needed_paths"] == []
    assert not (git_dir / "codeteam-ccjin-widen.json").exists()
    assert not (folder / ".jj").exists()
