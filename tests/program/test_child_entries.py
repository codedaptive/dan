# codechi:test rit
"""Fresh interpreter paths beyond the public argv and output cases in test_entry_points."""
import json
import shutil

import pytest

from dan.testing.program_tools import calls
from child_process import launch  # noqa: F401
from entry_team import ROOT, entry_path

pytestmark = pytest.mark.program


@pytest.mark.parametrize("entry,flags", [
    ("run_tool.py", []), ("run_tool.py", ["--watch"]), ("xcodebuild_watch.py", []),
])
def test_slot_child(tmp_path, launch, entry, flags):
    job = tmp_path / "slot.json"
    args = []
    if entry == "run_tool.py":
        job.write_text('{"state":"running","env":{"key":"value"}}')
        args.append(job)
    result = launch(ROOT / "bin/buildq/slot" / entry, *args, *flags, "xcodebuild", "build")
    assert (result.returncode, result.stdout, result.stderr) == (17, "built\n", "")
    assert calls(tmp_path, "xcodebuild") == [["build"]]
    assert all(args == ["-A", "-o", "pid=,ppid=,time="] for args in calls(tmp_path, "ps"))
    if args:
        settled = json.loads(job.read_text())
        assert (settled["state"], settled["exit"], settled["env"]) == ("done", 17, {})


def test_snapshot_child(tmp_path, launch):
    result = launch(ROOT / "share/claude-hooks/ccwuji-snapshot-run.py", "ccwuji")
    assert result.returncode == 0
    assert calls(tmp_path, "ccwuji") == [["snapshot", "--actor", "codeteam-zone-guard"]]
    assert "ccwuji_snapshot_failed" in (tmp_path / ".claude/audit/hook-events.log").read_text()


def test_detached_zone_fallback(tmp_path, launch):
    (tmp_path / ".git").mkdir()
    result = launch(ROOT / "bin/zone-tool", "job", "submit", "--class", "dev", "--wait", "0", "--",
                    "xcodebuild", "test", env={"CODETEAM_BUILDQ_LAUNCH": "launchctl"})
    assert result.returncode == 0, result.stdout + result.stderr
    job, = (tmp_path / "queue").glob("*.json")
    row = json.loads(job.read_text())
    assert row["fallback"] and row["state"] == "done" and row["exit"] == 0
    assert calls(tmp_path, "make") == [["-n", "--no-print-directory", "check"]]
    assert calls(tmp_path, "launchctl") == [["kickstart"]]
    assert calls(tmp_path, "xcodebuild") == [["test"]]
    assert "1 passed" in job.with_suffix(".log").read_text()


@pytest.mark.parametrize("entry", [
    "bin/codeteam-type-all", "scripts/interface_check.py", "scripts/interface_extract.py",
    "scripts/owners_check.py", "v2/smoke/run.py", "v2/smoke/restart_test.py", "v2/tools/statuscount.py",
])
def test_command_imports(launch, entry):
    result = launch(ROOT / entry, "--help")
    assert result.returncode == 0 and "usage:" in result.stdout


@pytest.mark.parametrize("entry,code,message", [
    ("bin/codeteam-own", 2, "refused no command"),
    ("bin/swift-test-xcode", 2, "usage: swift-test-xcode"),
    ("bin/py-syntax-check", 0, ""),
])
def test_tool_imports(launch, entry, code, message):
    result = launch(ROOT / entry)
    assert result.returncode == code and message in result.stderr


def test_check_team(tmp_path, launch):
    # Its machine-wide version report scans the checkout's teams directory even with an explicit path.
    (tmp_path / "bin").mkdir()
    (tmp_path / "lib").symlink_to(ROOT / "lib")
    script = shutil.copyfile(ROOT / "bin/codeteam-check-team", tmp_path / "bin/codeteam-check-team")
    (tmp_path / "teams").mkdir()
    (tmp_path / "teams/sample.toml").write_text("broken = [")
    result = launch(script, "sample")
    assert result.returncode == 1
    assert "check failed: TOMLDecodeError" in result.stdout and "sample.toml unreadable:" in result.stdout


@pytest.mark.parametrize("entry,args,expected", [
    ("bin/codeteam-check-manifests", ["."], "manifests: 1 load, 0 do not"),
    ("bin/codeteam-question", ["sample.toml", "list"], "0 open questions"),
])
def test_read_manifest(tmp_path, launch, entry, args, expected):
    (tmp_path / "sample.toml").write_text(
        f'product = "sample"\nrepo = "{tmp_path}"\nbase = "main"\n'
        '[[assistants]]\nname = "seat"\nagent = "repo-designer"\ntier = "design"\n')
    if entry == "bin/codeteam-question":
        machine = tmp_path / ".codeteam/machine.toml"
        machine.parent.mkdir(parents=True)
        machine.write_text(f'[memory.policy]\ncatalog = {json.dumps(str(tmp_path / "catalog"))}\n')
        policy = tmp_path / "catalog/products/sample/memory-access.toml"
        policy.parent.mkdir(parents=True)
        policy.write_text('[memory-access.repo-designer]\nrepo = "read-write"\n')
    result = launch(ROOT / entry, *args, env={"CODETEAM_SESSION": "seat", "CODETEAM_TEAM": "sample"})
    assert result.returncode == 0 and expected in result.stdout, result.stdout + result.stderr


@pytest.mark.parametrize("hook", ["agent-effort-guard.py", "worktree-create.py"])
def test_hook_manifest(tmp_path, launch, hook):
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'product = "sample"\nworktree_root = "{tmp_path}"\n')
    (tmp_path / "team/v2").mkdir(parents=True)
    (tmp_path / "team/v2/state.json").write_text('{"seat":{"restart_pending":true}}')
    result = launch(ROOT / "share/claude-hooks" / hook, event={"tool_name": "Agent", "name": "lead"},
                    env={"CODETEAM_MANIFEST": str(manifest), "CODETEAM_SESSION": "seat"})
    if hook == "agent-effort-guard.py":
        # creator hotfix 12-12 (Orc-Tao #33600): the restart mark no longer refuses a start
        assert result.returncode == 0 and "restart_pending" not in result.stdout, result.stdout + result.stderr
    else:
        assert result.returncode == 1 and "is not in a git worktree" in result.stderr


def test_cli_module(tmp_path, launch):
    (tmp_path / "codeteam2").symlink_to(ROOT / "v2/codeteam2")
    result = launch("-m", "codeteam2.cli", "--help")
    assert result.returncode == 0 and "usage: codeteam2" in result.stdout


def test_clear_incremental_module(tmp_path, launch):
    # Use the empty watchdog checkout so the one-off cleaner has no teams to act on.
    checkout = entry_path(tmp_path, "bin/codeteam-watchdog").parents[1]
    (checkout / "lib").symlink_to(ROOT / "lib")
    (tmp_path / "buildq").symlink_to(checkout / "bin/buildq")
    result = launch("-m", "buildq.watchdog.clear_incremental")
    assert result.returncode == 0 and result.stdout == "freed 0 bytes in total\n"


def test_slot_exec_records_exit(tmp_path, launch):
    result = launch(ROOT / "bin/codeteam-slot", "swift", "build",
                    env={"CODETEAM_BUILDQ_LAUNCH": "launchctl"})
    assert result.returncode == 0 and result.stdout.startswith("build -j "), result.stderr
    assert calls(tmp_path, "swift") == [result.stdout.split()]
    assert calls(tmp_path, "launchctl") == [["kickstart"]]
    job, = (tmp_path / "queue").glob("*.json")
    row = json.loads(job.read_text())
    assert row["fallback"] and row["state"] == "done" and row["exit"] == 0


def test_agentgap(tmp_path, launch):
    result = launch("-I", "-B", ROOT / "v2/tools/agentgap.py", "sample")
    assert result.returncode == 0 and result.stdout.startswith("calls 0;")
