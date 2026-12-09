import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture
def ccwuji_generated_write_folder(tmp_path):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    repo = team / "repo"
    request = team / "wo/zone/request-one"
    repo.mkdir(parents=True)
    request.parent.mkdir(parents=True)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_SWT": str(team / "workcrews/zone/swt"),
                "CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone", "CODETEAM_OWNS": "zone",
                "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(team / "team.toml"),
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid"})
    (team / "team.toml").write_text(
        '[land]\nhistory = "ccwuji"\ngenerated = { "other/Generated.swift" = ["zone/*.json"] }\n'
    )

    def git(folder, *args):
        return subprocess.run(["git", *args], cwd=folder, env=env, check=True,
                              capture_output=True, text=True).stdout.strip()

    git(repo, "init")
    for name in ("zone/schema.json", "other/Generated.swift"):
        target = repo / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("base\n")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "base")
    git(repo, "branch", "-M", "zone/zone")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "worktree", "add", "-b", "request/request-one", str(request), "zone/zone")
    record = Path(git(request, "rev-parse", "--absolute-git-dir")) / "wuji-folder.json"
    record.write_text(json.dumps({"kind": "request", "zone": "zone", "request": "request-one",
                                  "base": base, "work_order_paths": [], "needed_paths": [],
                                  "parent": "zone/zone"}) + "\n")
    return home, team, repo, request, env, git, record


@pytest.mark.parametrize("scenario,exit_code", [
    pytest.param("committed", 0, id="committed"),
    pytest.param("untracked", 0, id="untracked"),
    pytest.param("unedited", 2, id="unedited"),
    pytest.param("zone-moved", 2, id="zone-moved"),
    pytest.param("base-joined", 2, id="base-joined"),
    pytest.param("base-own", 0, id="base-own"),
    pytest.param("no-base", 0, id="no-base"),
    pytest.param("bad-base", 2, id="bad-base"),
    pytest.param("unnamed-base", 2, id="unnamed-base"),
    pytest.param("partner-merge", 2, id="partner-merge"),
    pytest.param("no-record", 2, id="no-record"),
    pytest.param("absent-history", 0, id="absent-history"),
    pytest.param("old-record", 2, id="old-record"),
])
def test_pretool_ccwuji_generated_writes(ccwuji_generated_write_folder, scenario, exit_code):
    home, team, repo, request, env, git, record = ccwuji_generated_write_folder
    if scenario == "zone-moved":
        (repo / "zone/schema.json").write_text("zone edit\n")
        git(repo, "add", "zone/schema.json")
        git(repo, "commit", "-m", "zone edit")
    elif scenario in ("base-joined", "base-own", "no-base", "bad-base", "unnamed-base"):
        base = git(repo, "rev-parse", "HEAD")
        (repo / "zone/schema.json").write_text("zone edit\n")
        git(repo, "add", "zone/schema.json")
        git(repo, "commit", "-m", "zone edit")
        boundary = git(repo, "rev-parse", "HEAD")
        git(request, "rebase", "zone/zone")
        own_path = "zone/schema.json" if scenario in ("base-own", "bad-base", "unnamed-base") else "notes.txt"
        (request / own_path).write_text("request edit\n")
        git(request, "add", own_path)
        git(request, "commit", "-m", "request edit")
        git(repo, "update-ref", "refs/heads/zone/zone", base)
        data = json.loads(record.read_text())
        if scenario == "no-base":
            del data["base"]
        else:
            data["base"] = {"bad-base": "bad", "unnamed-base": "0" * 40}.get(scenario, boundary)
        record.write_text(json.dumps(data))
    elif scenario == "partner-merge":
        git(repo, "checkout", "-b", "partner")
        (repo / "zone/schema.json").write_text("partner edit\n")
        git(repo, "add", "zone/schema.json")
        git(repo, "commit", "-m", "partner edit")
        git(request, "merge", "--no-ff", "partner", "-m", "merge partner")
    elif scenario == "untracked":
        (request / "zone/new.json").write_text("new input\n")
    elif scenario in ("committed", "no-record", "absent-history", "old-record"):
        (request / "zone/schema.json").write_text("request edit\n")
        if scenario in ("committed", "old-record"):
            git(request, "add", "zone/schema.json")
            git(request, "commit", "-m", "request edit")
    if scenario == "no-record":
        record.unlink()
    if scenario == "absent-history":
        (team / "team.toml").write_text(
            '[land]\ngenerated = { "other/Generated.swift" = ["zone/*.json"] }\n'
        )
    if scenario == "old-record":
        record.rename(record.with_name("mortar-folder.json"))
    path = request / "other/Generated.swift"
    payload = {"tool_name": "Write", "tool_input": {"file_path": str(path)}, "cwd": str(request)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == exit_code
    if exit_code:
        assert str(path) in result.stderr
    else:
        assert result.stderr == ""

