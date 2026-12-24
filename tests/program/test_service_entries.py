# codechi:test rit
"""Background commands and hooks run in their own interpreter, including deferred imports."""
import json
import shlex
import shutil

import pytest

from child_process import launch  # noqa: F401
from entry_team import ROOT, entry_path

pytestmark = pytest.mark.program
HOOKS = ROOT / "share/claude-hooks"


def test_runner_tick(tmp_path, launch):
    load = tmp_path / "load"
    load.write_text("idle 0.0")
    result = launch(ROOT / "bin/codeteam-buildq", "--standby", "--once",
                    env={"CODETEAM_BUILDQ_LOAD_FILE": str(load)})
    assert result.returncode == 0
    assert json.loads((tmp_path / "queue-runner.json").read_text())["used"] == 0


@pytest.mark.parametrize("entry,output", [
    ("bin/codeteam-watchdog", "free space unknown"),
    ("bin/codeteam-continue", ""),
])
def test_periodic_command(tmp_path, launch, entry, output):
    script = entry_path(tmp_path, entry)
    result = launch(script)
    assert result.returncode == 0 and output in result.stdout
    if entry.endswith("-continue"):
        assert "herdr:" in (script.parents[1] / "scratchpad/continue.log").read_text()


@pytest.fixture(scope="module")
def forwarder(tmp_path_factory):
    tool = tmp_path_factory.mktemp("forwarder")
    (tool / "bin").mkdir()
    shutil.copy2(ROOT / "bin/codeteam-mail-forward", tool / "bin/codeteam-mail-forward")
    shutil.copytree(ROOT / "lib/dan", tool / "lib/dan",
                    ignore=shutil.ignore_patterns("__pycache__", "tests", "contracts"))
    (tool / "bin/dan").symlink_to("../lib/dan")
    (tool / "v2/bin").mkdir(parents=True)
    note = tool / "v2/bin/codeteam2"
    note.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$NOTES"\n')
    note.chmod(0o755)
    return tool / "bin/codeteam-mail-forward"


@pytest.mark.parametrize("entry,hosts,output,exit_code,log_text,place,ssh_calls", [
    pytest.param({"to": "absent"}, {}, "", 0,
                 "no machine for sample.json (absent), left in place", "sample.json", 0, id="no-machine"),
    pytest.param({"to": "m1", "args": ["say", "x"]}, {"m1": {"ssh": "host1"}}, "", 0,
                 "", None, 1, id="no-program"),
    pytest.param({"to": "m1", "program": "recorder", "args": ["say", "x"]},
                 {"m1": {"ssh": "host1"}}, "-> team sample (FAILED)", 1,
                 "FORWARD FAILED on m1 sample.json (kept; retried next run)",
                 "sample.json", 1, id="failed"),
])
def test_forwarder(tmp_path, launch, forwarder, entry, hosts, output, exit_code, log_text, place, ssh_calls):
    box = tmp_path / ".local/state/codeteam/mail-outbox"
    box.mkdir(parents=True)
    (box / "sample.json").write_text(json.dumps(entry))
    (tmp_path / ".local/state/codeteam/hosts.json").write_text(json.dumps({"machines": hosts}))
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    calls = tmp_path / "ssh.calls"
    ssh = stubs / "ssh"
    ssh.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" >> {shlex.quote(str(calls))}\n"
                   f"printf '%s\\n' {shlex.quote(output)}\nexit {exit_code}\n")
    ssh.chmod(0o755)
    marker = tmp_path / "recorder.called"
    recorder = tmp_path / "recorder"
    recorder.write_text(f"#!/bin/sh\ntouch {shlex.quote(str(marker))}\n")
    recorder.chmod(0o755)
    notes = tmp_path / "notes"
    result = launch(forwarder, env={"PATH": f"{stubs}:/usr/bin:/bin", "PYTHONPATH": "", "NOTES": str(notes)})
    assert result.returncode == 0
    log = tmp_path / ".local/state/codeteam-mail-forward/forward.log"
    logged = log.read_text() if log.exists() else ""
    assert log_text in logged and "REFUSED on" not in logged
    assert (box / "sample.json").exists() == (place == "sample.json")
    assert [p.name for p in (box / "refused").glob("*")] == (["sample.json"] if place == "refused/sample.json" else [])
    assert (calls.read_text().splitlines().count("host1") if calls.exists() else 0) == ssh_calls
    assert not marker.exists()
    assert not notes.exists()


def test_runtime_mail(tmp_path, launch):
    result = launch(ROOT / "bin/codeteam-rt", "send", "sample", "ping", "hello")
    assert result.returncode == 0 and (tmp_path / "sample/inbox/ping.md").read_text() == "hello\n"


@pytest.mark.parametrize("entry,args", [
    ("bin/codeteam", ["sweep-accepted", "w0.toml", "--dry-run"]),
    ("bin/codeteam-land", ["w0.toml", "queue-run", "--help"]),
    ("v2/bin/codeteam2", ["ensure-loop", "w0.toml"]),
])
def test_team_command(launch, entry, args):
    result = launch(ROOT / entry, *args)
    assert result.returncode == 0, result.stdout + result.stderr


def test_watch_agent_team_lookup(tmp_path, launch):
    transcripts = tmp_path / ".claude/projects/project/sid/subagents"
    transcripts.mkdir(parents=True)
    (transcripts / "agent-abc.jsonl").write_text('{"type":"api-request","timestamp":"2026-01-01T00:00:00Z"}\n')
    (tmp_path / "teams").mkdir()
    (tmp_path / "teams/sample.toml").write_text(f'product = "sample"\nworktree_root = "{tmp_path}"\n')
    (tmp_path / "team/v2").mkdir(parents=True)
    (tmp_path / "team/v2/state.json").write_text('{"seat":{"sid":"sid"}}')
    result = launch(ROOT / "bin/watch-agent", "abc", "--max", "0")
    assert result.returncode == 4 and "retry wait" in result.stdout


def test_review_record_loads_zone_tool(tmp_path, launch):
    (tmp_path / ".git").mkdir()
    event = {"tool_input": {"subagent_type": "change-reviewer", "prompt": "Unit: sample"}, "tool_response": "PASS"}
    result = launch(HOOKS / "review-record.py", event=event)
    assert result.returncode == 0
    review, = json.loads((tmp_path / ".git/codeteam-test-guards.json").read_text())["reviews"]
    assert (review["unit"], review["verdict"]) == ("sample", "PASS")


def test_harness_manifest_root(tmp_path, launch):
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'worktree_root = "{tmp_path}"\n')
    result = launch(HOOKS / "harness-guard.py", env={"CODETEAM_MANIFEST": str(manifest),
                    "CODETEAM_HOME": str(tmp_path / "tool")},
                    event={"tool_name": "Edit", "tool_input": {"file_path": "team/roles/lead"}})
    assert result.returncode == 0 and json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_zone_guard_manifest(tmp_path, launch):
    manifest = tmp_path / "sample.toml"
    manifest.write_text('[v2]\nidle_mode = "clear"\n')
    result = launch(HOOKS / "zone-guard.py", "start", env={"CODETEAM_MANIFEST": str(manifest)})
    assert result.returncode == 0 and "/start-clean" in result.stdout


@pytest.mark.parametrize("hook", ["provenance.py", "effort-mode.py", "worktree-remove.py", "shell-loop-guard.py"])
def test_hook_event(launch, hook):
    result = launch(HOOKS / hook, event={"hook_event_name": "PreToolUse", "tool_name": "Bash",
                                        "tool_input": {"command": "for x in a b; do echo $x; done"}})
    assert result.returncode == 0
    if hook == "shell-loop-guard.py":
        assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
