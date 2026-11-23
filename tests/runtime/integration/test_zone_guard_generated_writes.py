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
    if scenario != "partner-only":
        own_path = "other/unlisted.txt" if scenario == "partner-joined" else "zone/schema.json"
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
