import json
import os
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]


def _case(tmp_path, planned):
    tree = tmp_path / "repo"
    tree.mkdir()
    home = tmp_path / "home"
    home.mkdir()
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "Test User"\nemail = "test@example.invalid"\n')
    env = dict(os.environ, HOME=str(home), CODETEAM_HOME=str(home / "codeteam"),
               JJ_CONFIG=str(config), JJ_USER="Test User", JJ_EMAIL="test@example.invalid",
               SSH_AUTH_SOCK=str(tmp_path / "dummy.sock"),
               GIT_SSH_COMMAND="codeteam-own timeout -o BatchMode=yes")

    def jj(*args):
        subprocess.run(["jj", *args], cwd=tree, env=env, check=True, capture_output=True, text=True)

    jj("git", "init")
    (tree / ".gitignore").write_text(".test-record-preflight-plan.jsonl\n")
    (tree / "planned.txt").write_text("base\n")
    (tree / "unplanned.txt").write_text("base\n")
    jj("commit", "-m", "base")
    jj("bookmark", "create", "base", "-r", "@-")
    (tree / "planned.txt").write_text("changed\n")
    (tree / "unplanned.txt").write_text("changed\n")
    (tree / ".test-record-preflight-plan.jsonl").write_text(
        json.dumps({"time": "2026-01-02T03:04:05+00:00", "files": planned}) + "\n")
    team = tmp_path / "team"
    wo_dir = team / "land/wo"
    wo_dir.mkdir(parents=True)
    (wo_dir / "job.json").write_text(json.dumps({"tree": str(tree), "bookmark": "base", "zone": "cli"}))
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "test"\nrepo = {json.dumps(str(tree))}\nbase = "base"\n'
                        f'worktree_root = {json.dumps(str(team))}\n[land]\nv55 = true\n')
    coordinator = tmp_path / "coordinator"
    coordinator.mkdir()
    result = subprocess.run([sys.executable, str(ROOT / "bin/codeteam"), "plan-check", str(manifest), "job"],
                            cwd=coordinator, env=env, capture_output=True, text=True)
    return result, team


def test_plan_check_jj_diff_files_only_unplanned_finding(tmp_path):
    result, team = _case(tmp_path, ["planned.txt"])
    assert result.returncode == 1, result.stderr
    assert "unplanned-file unplanned.txt:" in result.stdout
    items = json.loads((team / "land/findings/job.json").read_text())
    assert len(items) == 1
    assert {key: items[0][key] for key in ("id", "by", "kind", "where", "state")} == {
        "id": "job#1", "by": "plan-check", "kind": "unplanned-file",
        "where": "unplanned.txt", "state": "refused"}
    assert all(item["where"] != "planned.txt" for item in items)


def test_plan_check_jj_diff_all_planned_makes_no_findings_folder(tmp_path):
    result, team = _case(tmp_path, ["planned.txt", "unplanned.txt"])
    assert result.returncode == 0, result.stderr
    assert "plan-check job: every changed file is in the plan (2 files)" in result.stdout
    assert not (team / "land/findings").exists()
