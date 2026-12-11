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
                          cwd=payload["cwd"], env=env, text=True, capture_output=True, timeout=60)


@pytest.mark.parametrize("case", [
    pytest.param("new-outside", id="new-outside"),
    pytest.param("tracked-outside", id="tracked-outside"),
    pytest.param("inside-new", id="inside-new"),
    pytest.param("inside-tracked", id="inside-tracked"),
    pytest.param("generated", id="generated"),
    pytest.param("receipt", id="ccjin-receipt"),
    pytest.param("receipt-removed", id="receipt-removed"),
    pytest.param("dirty-before", id="dirty-before"),
    pytest.param("subagent", id="subagent"),
    pytest.param("unwalled", id="unwalled"),
    pytest.param("no-record", id="no-record"),
    pytest.param("pairing", id="pairing"),
    pytest.param("fifo", id="fifo"),
    pytest.param("no-worktree", id="no-worktree"),
    pytest.param("bad-record", id="bad-record"),
    pytest.param("committed-outside", id="committed-outside"),
    pytest.param("unowned", id="unowned"),
    pytest.param("owns-inside", id="owns-inside"),
])
def test_shell_writes(shell_tree, case):
    home, team, request, env = shell_tree
    if case in {"receipt", "receipt-removed"} and not shutil.which("ccjin"):
        pytest.skip("ccjin is not on PATH")
    if case == "unwalled":
        env.pop("CODETEAM_SWT")
    if case in {"unowned", "owns-inside"}:
        env["CODETEAM_ZONE"] = "."
        manifest = team / "team.toml"
        manifest.write_text(manifest.read_text().replace('path = "zone"', 'path = "."\nowns = ["zone"]'))
        team_json = team / "team/team.json"
        team_json.parent.mkdir()
        team_json.write_text(json.dumps({"lanes": {"zone": {"path": ".", "owns": ["zone"]},
                                                   "other": {"path": "other"}}}))
    if case == "no-worktree":
        request = team / "plain"
        request.mkdir()
    if case == "fifo":
        os.mkfifo(request / "other/fifo")
        (request / "other/tracked.txt").unlink()
        os.mkfifo(request / "other/tracked.txt")
    if case in {"receipt", "receipt-removed"}:
        subprocess.run(["ccjin", "init", "--no-learn", "--json"], cwd=request,
                       env=dict(env, CODETEAM_MANIFEST=""), check=True, capture_output=True)
        command = "ccjin run a-check --json"
        path = request / "validation/jin/a-check"
        if case == "receipt-removed":
            subprocess.run(["ccjin", "run", "a-check", "--json"], cwd=request,
                           env=env, check=True, capture_output=True)
            path, = path.glob("*.json")
            receipt_content = path.read_bytes()
            subprocess.run(["git", "add", "-f", "validation/jin"], cwd=request, env=env, check=True)
            subprocess.run(["git", "commit", "-qm", "receipt base"], cwd=request, env=env, check=True)
            base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=request, env=env, check=True,
                                  capture_output=True, text=True).stdout.strip()
            subprocess.run(["git", "update-ref", "refs/heads/zone/zone", base], cwd=team / "repo",
                           env=env, check=True)
            git_dir = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=request, env=env,
                                     check=True, capture_output=True, text=True).stdout.strip()
            folder_record = Path(git_dir) / "wuji-folder.json"
            folder_data = json.loads(folder_record.read_text())
            folder_data["base"] = base
            folder_record.write_text(json.dumps(folder_data))
            script = home / "replace_receipt.py"
            script.write_text(f"from pathlib import Path\nPath({str(path)!r}).unlink()\n"
                              f"Path({str(request / 'zone/schema.json')!r}).write_text('changed\\n')\n")
            command = f"{shlex.quote(sys.executable)} {shlex.quote(str(script))} && {command}"
    else:
        rel = {"tracked-outside": "other/tracked.txt", "inside-new": "zone/new.txt",
               "inside-tracked": "zone/schema.json", "generated": "other/Generated.swift",
               "dirty-before": "other/tracked.txt", "fifo": "zone/new.txt",
               "owns-inside": "zone/new.txt", "unowned": "unowned/new.txt",
               "no-worktree": "new.txt"}.get(case, "other/new.txt")
        path = request / rel
        if case == "unowned":
            path.parent.mkdir()
        if case == "dirty-before":
            path.write_text("previous work\n")
        script = home / "write.py"
        script.write_text("from pathlib import Path\n" +
                          (f"Path({str(request / 'zone/schema.json')!r}).write_text('input changed\\n')\n"
                           if case == "generated" else "") +
                          f"Path({str(path)!r}).write_text('call changed\\n')\n")
        if case == "committed-outside":   # inside the script, where the pretool check cannot read the git words
            with script.open("a") as text:
                text.write("import subprocess\nsubprocess.run(['git', 'add', 'other/new.txt'], check=True)\n"
                           "subprocess.run(['git', 'commit', '-qm', 'call'], check=True)\n")
        command = f"{shlex.quote(sys.executable)} {shlex.quote(str(script))}"
    payload = {"tool_name": "Bash", "tool_input": {"command": command},
               "cwd": str(request), "tool_use_id": "call-1"}
    if case == "subagent":
        payload["agent_id"] = "agent-1"
    record = team / "workcrews/zone/ledger/shell-writes/call-1.json"
    quarantine = record.parent / "quarantine/call-1"
    if case == "bad-record":
        record.parent.mkdir(parents=True)
        record.write_text("{not json")
        result = hook("context", payload, env)
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
        assert not record.exists()
        return
    if case != "no-record":
        pre = hook("pretool", payload, env)
        assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
    recorded = record.is_file()
    run = subprocess.run(command, cwd=request, env=env, shell=True, text=True, capture_output=True)
    assert run.returncode == 0, run.stderr
    if case == "receipt-removed":
        assert not path.exists()
        replacement, = path.parent.glob("*.json")
        assert replacement != path
        status = subprocess.run(["ccjin", "status", "--json"], cwd=request, env=env,
                                check=True, capture_output=True, text=True)
        assert next(row for row in json.loads(status.stdout)["checks"] if row["id"] == "a-check")["receipt"] == replacement.stem
    if case == "pairing":
        other = hook("context", dict(payload, tool_use_id="call-2"), env)
        assert (other.returncode, other.stdout, other.stderr) == (0, "", "")
        assert path.read_text() == "call changed\n"
        assert record.is_file()
    result = hook("context", payload, env)
    assert result.returncode == 0
    assert result.stderr == ""
    if case in {"inside-new", "inside-tracked", "generated", "receipt", "unwalled", "no-record",
                "fifo", "no-worktree", "owns-inside"}:
        assert result.stdout == ""
        if case == "no-worktree":
            assert not record.parent.exists()
        if case == "receipt":
            assert list(path.glob("*.json"))
            assert list(path.glob("tests-*.txt"))
        else:
            assert path.read_text() == "call changed\n"
        if case == "generated":
            assert (request / "zone/schema.json").read_text() == "input changed\n"
        if case not in {"unwalled", "no-record", "no-worktree"}:
            assert recorded
            assert not record.exists()
        return
    assert result.stdout
    output = json.loads(result.stdout)
    assert output["decision"] == "block"
    reason = output["reason"]
    assert str(path.relative_to(request)) in reason
    assert str(quarantine) in reason
    if case == "committed-outside":
        assert "commit" in reason.lower()
        assert "HEAD" in reason
        assert "removed" not in reason.lower()
        committed = subprocess.run(["git", "show", "HEAD:other/new.txt"], cwd=request, env=env,
                                   check=True, text=True, capture_output=True)
        assert committed.stdout == "call changed\n"
    elif case == "receipt-removed":
        assert "restored" in reason.lower()
        assert path.read_bytes() == receipt_content
    elif case == "tracked-outside":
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


@pytest.mark.parametrize("case", [
    pytest.param("zone-moved-soft", id="zone-moved-soft"),
    pytest.param("reset-hard-published", id="reset-hard-published"),
    pytest.param("zone-folder-write", id="zone-folder-write"),
    pytest.param("zone-folder-moved", id="zone-folder-moved"),
    pytest.param("zone-folder-other-process", id="zone-folder-other-process"),
])
def test_shell_writes_when_folder_moves(shell_tree, case):
    home, team, request, env = shell_tree
    repo = team / "repo"

    def git(folder, *args):
        return subprocess.run(["git", *args], cwd=folder, env=env, check=True,
                              capture_output=True, text=True).stdout.strip()

    base = git(request, "rev-parse", "HEAD")
    if case in {"zone-moved-soft", "reset-hard-published", "zone-folder-moved"}:
        (repo / "other/tracked.txt").write_text("published\n")
        git(repo, "add", "other/tracked.txt")
        tree = git(repo, "write-tree")
        published = git(repo, "commit-tree", tree, "-p", base, "-m", "published")
        git(repo, "restore", "--staged", "--worktree", "other/tracked.txt")
    if case == "reset-hard-published":
        (request / "zone/work.txt").write_text("request work\n")
        git(request, "add", "zone/work.txt")
        git(request, "commit", "-m", "request work")
    if case.startswith("zone-folder"):
        folder = team / "zwt/zone"
        folder.parent.mkdir(parents=True)
        git(repo, "worktree", "add", "--detach", str(folder), base)
        git_dir = Path(git(folder, "rev-parse", "--absolute-git-dir"))
        (git_dir / "wuji-folder.json").write_text(json.dumps({"kind": "zone", "zone": "zone", "base": base}))
    else:
        folder = request
    if case == "zone-folder-other-process":
        (folder / "other/tracked.txt").write_text("other process\n")

    commands = {
        "zone-moved-soft": f"git update-ref refs/heads/zone/zone {published}\ngit reset --soft {published}\n"
            if case == "zone-moved-soft" else "",
        "reset-hard-published": f"git reset --hard {published}\n" if case == "reset-hard-published" else "",
        "zone-folder-write": "printf 'call wrote\\n' > other/new.txt\n",
        "zone-folder-moved": f"git reset --hard {published}\n" if case == "zone-folder-moved" else "",
        "zone-folder-other-process": "printf 'call wrote\\n' > other/docs.md\n",
    }
    script = home / "move.sh"
    script.write_text("set -e\n" + commands[case])
    command = f"bash {shlex.quote(str(script))}"
    record_dir = team / "workcrews/zone/ledger/shell-writes"
    for call_id in (["call-1", "call-2"] if case == "zone-folder-moved" else ["call-1"]):
        if call_id == "call-2":
            script.write_text(":\n")
        payload = {"tool_name": "Bash", "tool_input": {"command": command},
                   "cwd": str(folder), "tool_use_id": call_id}
        pre = hook("pretool", payload, env)
        assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
        run = subprocess.run(command, cwd=folder, env=env, shell=True, text=True, capture_output=True)
        assert run.returncode == 0, run.stderr
        result = hook("context", payload, env)
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
        assert not (record_dir / f"{call_id}.json").exists()
        assert not (record_dir / "quarantine" / call_id).exists()
    if case == "zone-moved-soft":
        assert (folder / "other/tracked.txt").read_text() == "base\n"
    elif case in {"reset-hard-published", "zone-folder-moved"}:
        assert (folder / "other/tracked.txt").read_text() == "published\n"
    elif case == "zone-folder-write":
        assert (folder / "other/new.txt").read_text() == "call wrote\n"
    else:
        assert (folder / "other/tracked.txt").read_text() == "other process\n"
        assert (folder / "other/docs.md").read_text() == "call wrote\n"
    if case == "zone-folder-moved":
        assert git(folder, "status", "--porcelain") == ""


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
