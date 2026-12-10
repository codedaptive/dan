"""Shell write checks need a real request worktree and hook processes."""
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

import pytest


HOOK = Path(__file__).resolve().parents[3] / "share/claude-hooks/zone-guard.py"


@pytest.fixture
def shell_tree(tmp_path):
    home = tmp_path / "home"
    team = home / "devlop/team-x"
    repo = team / "repo"
    request = team / "wo/zone/request-one"
    repo.mkdir(parents=True)
    request.parent.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("CODETEAM_", "CT_", "GIT_", "PYTHON", "HERDR_"))}
    env.update(HOME=str(home), CODETEAM_HOME=str(home / "devlop/codeteam"),
               CODETEAM_SWT=str(team / "workcrews/zone/swt"), CODETEAM_SESSION="zone",
               CODETEAM_ZONE="zone", CODETEAM_OWNS="zone", CODETEAM_MANIFEST=str(team / "team.toml"),
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid")
    (team / "team.toml").write_text(
        'product = "codeteam"\n[land]\nhistory = "ccwuji"\n'
        'root_files = ["jin.toml", "validation"]\n'
        'generated = { "other/Generated.swift" = ["zone/*.json"] }\n'
        '[[lanes]]\nname = "zone"\npath = "zone"\n')

    def git(folder, *args):
        return subprocess.run(["git", *args], cwd=folder, env=env, check=True,
                              capture_output=True, text=True).stdout.strip()

    git(repo, "init")
    for name in ("zone/schema.json", "other/Generated.swift", "other/tracked.txt"):
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("base\n")
    (repo / "jin.toml").write_text(
        '[[check]]\nid = "a-check"\nkind = "command"\nlevel = "unit"\n'
        'covers = ["zone"]\nrun = ["bash", "-c", "test -f zone/schema.json"]\n')
    git(repo, "add", ".")
    git(repo, "commit", "-m", "base")
    git(repo, "branch", "-M", "zone/zone")
    base = git(repo, "rev-parse", "HEAD")
    git(repo, "worktree", "add", "-b", "request/request-one", str(request), "zone/zone")
    record = Path(git(request, "rev-parse", "--absolute-git-dir")) / "wuji-folder.json"
    record.write_text(json.dumps({"kind": "request", "zone": "zone", "request": "request-one",
                                  "base": base, "work_order_paths": [], "needed_paths": [],
                                  "parent": "zone/zone"}))
    return home, team, request, env


def hook(mode, payload, env):
    return subprocess.run([sys.executable, str(HOOK), mode], input=json.dumps(payload),
                          cwd=payload["cwd"], env=env, text=True, capture_output=True)


@pytest.mark.parametrize("case", [
    pytest.param("new-outside", id="new-outside"),
    pytest.param("tracked-outside", id="tracked-outside"),
    pytest.param("inside-new", id="inside-new"),
    pytest.param("inside-tracked", id="inside-tracked"),
    pytest.param("generated", id="generated"),
    pytest.param("receipt", id="ccjin-receipt"),
    pytest.param("dirty-before", id="dirty-before"),
    pytest.param("subagent", id="subagent"),
    pytest.param("unwalled", id="unwalled"),
    pytest.param("no-record", id="no-record"),
    pytest.param("pairing", id="pairing"),
])
def test_shell_writes(shell_tree, case):
    home, team, request, env = shell_tree
    if case == "receipt" and not shutil.which("ccjin"):
        pytest.skip("ccjin is not on PATH")
    if case == "unwalled":
        env.pop("CODETEAM_SWT")
    if case == "receipt":
        subprocess.run(["ccjin", "init", "--no-learn", "--json"], cwd=request,
                       env=dict(env, CODETEAM_MANIFEST=""), check=True, capture_output=True)
        command = "ccjin run a-check --json"
        path = request / "validation/jin/a-check"
    else:
        rel = {"tracked-outside": "other/tracked.txt", "inside-new": "zone/new.txt",
               "inside-tracked": "zone/schema.json", "generated": "other/Generated.swift",
               "dirty-before": "other/tracked.txt"}.get(case, "other/new.txt")
        path = request / rel
        if case == "dirty-before":
            path.write_text("previous work\n")
        script = home / "write.py"
        script.write_text("from pathlib import Path\n" +
                          (f"Path({str(request / 'zone/schema.json')!r}).write_text('input changed\\n')\n"
                           if case == "generated" else "") +
                          f"Path({str(path)!r}).write_text('call changed\\n')\n")
        command = f"{shlex.quote(sys.executable)} {shlex.quote(str(script))}"
    payload = {"tool_name": "Bash", "tool_input": {"command": command},
               "cwd": str(request), "tool_use_id": "call-1"}
    if case == "subagent":
        payload["agent_id"] = "agent-1"
    record = team / "workcrews/zone/ledger/shell-writes/call-1.json"
    quarantine = record.parent / "quarantine/call-1"
    if case != "no-record":
        pre = hook("pretool", payload, env)
        assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
    recorded = record.is_file()
    run = subprocess.run(command, cwd=request, env=env, shell=True, text=True, capture_output=True)
    assert run.returncode == 0, run.stderr
    if case == "pairing":
        other = hook("context", dict(payload, tool_use_id="call-2"), env)
        assert (other.returncode, other.stdout, other.stderr) == (0, "", "")
        assert path.read_text() == "call changed\n"
        assert record.is_file()
    result = hook("context", payload, env)
    assert result.returncode == 0
    assert result.stderr == ""
    if case in {"inside-new", "inside-tracked", "generated", "receipt", "unwalled", "no-record"}:
        assert result.stdout == ""
        if case == "receipt":
            assert list(path.glob("*.json"))
            assert list(path.glob("tests-*.txt"))
        else:
            assert path.read_text() == "call changed\n"
        if case == "generated":
            assert (request / "zone/schema.json").read_text() == "input changed\n"
        if case not in {"unwalled", "no-record"}:
            assert recorded
            assert not record.exists()
        return
    assert result.stdout
    output = json.loads(result.stdout)
    assert output["decision"] == "block"
    reason = output["reason"]
    assert str(path.relative_to(request)) in reason
    assert str(quarantine) in reason
    if case == "tracked-outside":
        assert "restored" in reason.lower()
        assert path.read_text() == "base\n"
        patches = [p for p in quarantine.rglob("*") if p.is_file()]
        assert len(patches) == 1
        assert "-base" in patches[0].read_text()
        assert "+call changed" in patches[0].read_text()
    elif case == "dirty-before":
        assert "left" in reason.lower()
        assert path.read_text() == "call changed\n"
    else:
        assert "removed" in reason.lower()
        assert not path.exists()
        assert (quarantine / path.relative_to(request)).read_text() == "call changed\n"
    assert recorded
    assert not record.exists()


def test_shell_writes_with_hotfix_notice(shell_tree):
    home, team, request, env = shell_tree
    notice = team / "land/wo/request-one.hotfix-notice"
    notice.parent.mkdir(parents=True)
    notice.write_text("Hotfix notice\nwith another line.\n")
    path = request / "other/new.txt"
    script = home / "write.py"
    script.write_text(f"from pathlib import Path\nPath({str(path)!r}).write_text('new\\n')\n")
    command = f"{shlex.quote(sys.executable)} {shlex.quote(str(script))}"
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(request),
               "tool_use_id": "notice-call", "agent_id": "lead-id", "agent_type": "request-lead"}
    pre = hook("pretool", payload, env)
    assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
    subprocess.run(command, cwd=request, env=env, shell=True, check=True, capture_output=True)
    result = hook("context", payload, env)
    assert (result.returncode, result.stderr) == (0, "")
    output = json.loads(result.stdout)
    assert output.get("decision") == "block"
    assert "other/new.txt" in output["reason"]
    assert output["hookSpecificOutput"]["additionalContext"] == "Hotfix notice\nwith another line.\n"
    assert not path.exists()
