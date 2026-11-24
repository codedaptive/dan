import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture
def generated_write_folder(tmp_path):
    home = tmp_path / "home"
    team = home / "devlop/team-example"
    request = team / "wo/zone/request-one"
    request.mkdir(parents=True)
    env = {key: value for key, value in os.environ.items()
           if not key.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON"))}
    env.update({"HOME": str(home), "CODETEAM_SWT": str(team / "workcrews/zone/swt"),
                "CODETEAM_SESSION": "zone", "CODETEAM_ZONE": "zone", "CODETEAM_OWNS": "zone",
                "CODETEAM_HOME": str(home / "devlop/codeteam"),
                "CODETEAM_MANIFEST": str(team / "team.toml")})
    (team / "team.toml").write_text(
        'orchestrator_owns = ["orc/Gen.swift"]\n'
        '[land]\ngenerated = { "other/Generated.swift" = ["zone/schema.json"], '
        '"orc/Gen.swift" = ["zone/schema.json"] }\n'
    )
    jj = ["jj", "--config", "user.name=Test", "--config", "user.email=test@example.invalid"]
    subprocess.run(jj + ["git", "init", str(request)], env=env, check=True, capture_output=True, text=True)

    def run_jj(*args):
        return subprocess.run(jj + list(args), cwd=request, env=env, check=True,
                              capture_output=True, text=True).stdout.strip()

    for name in ("zone/schema.json", "other/Generated.swift", "other/unlisted.txt", "orc/Gen.swift"):
        target = request / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("base\n")
    for args in (("describe", "-m", "base"), ("bookmark", "create", "zone/zone"), ("new",)):
        run_jj(*args)
    base = run_jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
    record = team / "land/wo/request-one.json"
    record.parent.mkdir(parents=True)
    data = {"tree": str(request), "workspace": "rwt-request-one", "bookmark": "zone/zone", "base": base}
    record.write_text(json.dumps(data))
    return home, request, env, run_jj, record, data


@pytest.fixture
def mr_generated_write_folder(tmp_path):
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
        '[land]\nhistory = "mr"\ngenerated = { "other/Generated.swift" = ["zone/*.json"] }\n'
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
    record = Path(git(request, "rev-parse", "--absolute-git-dir")) / "mortar-folder.json"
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
    pytest.param("jj-team", 2, id="jj-team"),
])
def test_pretool_mr_generated_writes(mr_generated_write_folder, scenario, exit_code):
    home, team, repo, request, env, git, record = mr_generated_write_folder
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
    elif scenario in ("committed", "no-record", "jj-team"):
        (request / "zone/schema.json").write_text("request edit\n")
        if scenario == "committed":
            git(request, "add", "zone/schema.json")
            git(request, "commit", "-m", "request edit")
    if scenario == "no-record":
        record.unlink()
    if scenario == "jj-team":
        (team / "team.toml").write_text(
            '[land]\ngenerated = { "other/Generated.swift" = ["zone/*.json"] }\n'
        )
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


@pytest.mark.parametrize("edited,tool,path,record_bookmark,exit_code", [
    pytest.param(True, "Write", "other/Generated.swift", "zone/zone", 0, id="edited-write-generated"),
    pytest.param(True, "Bash", "other/Generated.swift", "zone/zone", 0, id="edited-bash-generated"),
    pytest.param(False, "Write", "other/Generated.swift", "zone/zone", 2, id="unedited-generated"),
    pytest.param(True, "Write", "other/unlisted.txt", "zone/zone", 2, id="edited-unlisted"),
    pytest.param(True, "Write", "orc/Gen.swift", "zone/zone", 2, id="edited-orchestrator-owned"),
    pytest.param(True, "Write", "other/Generated.swift", None, 2, id="missing-record"),
    pytest.param(True, "Write", "other/Generated.swift", "zone/nope", 2, id="jj-fails"),
])
def test_pretool_generated_writes(generated_write_folder, edited, tool, path, record_bookmark, exit_code):
    home, request, env, _, record, data = generated_write_folder
    if record_bookmark is None:
        record.unlink()
    else:
        data["bookmark"] = record_bookmark
        record.write_text(json.dumps(data))
    if edited:
        (request / "zone/schema.json").write_text("edited\n")
    tool_input = ({"file_path": str(request / path)} if tool == "Write"
                  else {"command": f"echo x > {path}"})
    payload = {"tool_name": tool, "tool_input": tool_input, "cwd": str(request)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == exit_code
    if exit_code:
        assert str(request / path) in result.stderr
    else:
        assert result.stderr == ""


@pytest.mark.parametrize("scenario,exit_code", [
    pytest.param("partner-only", 2, id="partner-only"),
    pytest.param("set-joined", 0, id="set-joined"),
    pytest.param("lone-joined", 0, id="lone-joined"),
    pytest.param("partner-joined", 2, id="partner-joined"),
    pytest.param("lone-rebased-joined", 0, id="lone-rebased-joined"),
    pytest.param("boundary-sibling", 2, id="boundary-sibling"),
    pytest.param("boundary-own", 0, id="boundary-own"),
    pytest.param("bad-boundary-own", 2, id="bad-boundary-own"),
    pytest.param("null-boundary-own", 2, id="null-boundary-own"),
    pytest.param("no-boundary-sibling", 0, id="no-boundary-sibling"),
])
def test_pretool_generated_writes_own_ancestry(generated_write_folder, scenario, exit_code):
    home, request, env, jj, record, data = generated_write_folder
    if scenario in ("partner-only", "set-joined", "partner-joined"):
        partner_path = "zone/schema.json" if scenario == "partner-only" else "other/unlisted.txt"
        (request / partner_path).write_text("partner\n")
        jj("commit", "-m", "partner")
        partner = jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
        jj("new", data["base"], partner)
        data.update({"v55_set": "set-one", "partners": ["partner"],
                     "merge_parents": [data["base"], partner]})
    if scenario in ("boundary-sibling", "no-boundary-sibling", "boundary-own"):
        (request / "zone/schema.json").write_text("sibling edit\n")
        jj("commit", "-m", "sibling edit")
        if scenario != "no-boundary-sibling":
            data["zone_boundary"] = jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
    if scenario != "partner-only":
        own_path = ("other/unlisted.txt" if scenario in
                    ("partner-joined", "boundary-sibling", "no-boundary-sibling") else "zone/schema.json")
        (request / own_path).write_text("own edit\n")
        jj("commit", "-m", "own edit")
        own = jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
        if scenario == "lone-rebased-joined":
            change = jj("log", "--no-graph", "-r", own, "-T", "change_id")
            jj("new", data["base"])
            (request / "other/unlisted.txt").write_text("new zone base\n")
            jj("commit", "-m", "new zone base")
            newer = jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
            jj("rebase", "-s", own, "-o", newer)
            own = jj("log", "--no-graph", "-r", change, "-T", "commit_id")
            jj("new", own)
        jj("bookmark", "set", "zone/zone", "-r", own)
        data["joined"] = "2026-11-22T00:00:00Z"
        if scenario in ("set-joined", "partner-joined"):
            jj("new", partner)
            partner_path = "zone/schema.json" if scenario == "partner-joined" else "other/partner.txt"
            (request / partner_path).write_text("new partner\n")
            jj("commit", "-m", "new partner")
            partner = jj("log", "--no-graph", "-r", "@-", "-T", "commit_id")
            jj("new", own, partner)
            data["merge_parents"] = [own, partner]
    if scenario in ("bad-boundary-own", "null-boundary-own"):
        data["zone_boundary"] = "bad" if scenario == "bad-boundary-own" else None
    record.write_text(json.dumps(data))
    path = "other/Generated.swift"
    payload = {"tool_name": "Write", "tool_input": {"file_path": str(request / path)}, "cwd": str(request)}
    result = subprocess.run([sys.executable, str(HOOK), "pretool"], input=json.dumps(payload),
                            text=True, capture_output=True, env=env, check=False)
    log = home / ".claude/audit/hook-events.log"
    assert not log.exists() or "error_fail_open" not in log.read_text()
    assert result.returncode == exit_code
    if exit_code:
        assert str(request / path) in result.stderr
    else:
        assert result.stderr == ""
