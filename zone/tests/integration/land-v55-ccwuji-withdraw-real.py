"""Squash withdrawal through codeteam-land on a real ccwuji team."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")
LAND = Path(__file__).resolve().parents[3] / "bin/codeteam-land"


@pytest.mark.parametrize("case", ["archive-ref", "fixes-carried"])
def test_squash_withdraw_real(ccwuji_sandbox, tmp_path, monkeypatch, case):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ["app"], ["integration", "zone/app"], remote="origin.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    root = tmp_path / "team"
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(root))}\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\nnotify = "true"\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "app=app", "--require-none", "--actor", "codeteam-land")
    zone = root / "zwt/app"
    zone.parent.mkdir(parents=True)
    ccwuji(repo, "folder", "zone", "app", str(zone), "--actor", "codeteam-land")
    request = tmp_path / "request"
    ccwuji(repo, "folder", "request", "app", "work", str(request), "--paths", "app", "--actor", "test")
    (request / "app/file").write_text("zone work\n")
    ccwuji(request, "save", "zone work")
    ccwuji(request, "join")
    land = root / "land"
    land.mkdir(parents=True)
    if case == "fixes-carried":
        (land / "slow-tests.json").write_text(json.dumps([{
            "id": "slow#1", "zone": "app", "opened": "2026-11-15T00:00:00Z",
            "from": {"wo": "zone/app", "stage": "G4", "commit": command(repo, "git", "rev-parse", "main")},
            "total_s": 960.0, "steps": [{"name": "zone-test", "seconds": 960.0}],
            "state": "open", "closed": None, "closed_by": None,
        }]))
    squash = subprocess.run([sys.executable, str(LAND), str(manifest), "squash", "app",
                             *(["--fixes", "slow#1"] if case == "fixes-carried" else [])],
                            cwd=repo, text=True, capture_output=True)
    assert squash.returncode == 0, squash.stderr
    _, change, commit = next(line.split() for line in squash.stdout.splitlines() if line.startswith("squash "))
    assert command(repo, "git", "rev-parse", f"refs/wuji/squash/app") == commit

    withdrawn = subprocess.run([sys.executable, str(LAND), str(manifest), "squash-withdraw", "app",
                               "--reason", "review interrupted"], cwd=repo, text=True, capture_output=True)

    assert withdrawn.returncode == 0, withdrawn.stderr
    if case == "archive-ref":
        assert command(repo, "git", "rev-parse", f"refs/archive/squash/{change}") == commit
    else:
        assert json.loads((land / "v55-fixes.json").read_text()) == {"zone/app": ["slow#1"], f"commit/{commit}": ["slow#1"]}


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
