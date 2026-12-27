# codechi:test zit
"""Failed mail stays queued until it can be delivered or must be refused."""
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from dan.paths.env_name import env_name
from dan.paths.mail_hosts import mail_hosts
from dan.paths.mail_outbox import mail_outbox


ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="module")
def forwarder(tmp_path_factory):
    tool = tmp_path_factory.mktemp("forwarder")
    (tool / "bin").mkdir()
    shutil.copy2(ROOT / "bin/codeteam-mail-forward", tool / "bin/codeteam-mail-forward")
    shutil.copytree(ROOT / "lib/dan", tool / "lib/dan",
                    ignore=shutil.ignore_patterns("__pycache__", "tests", "contracts"))
    (tool / "bin/dan").symlink_to("../lib/dan")
    (tool / "v2/bin").mkdir(parents=True)
    fake = tool / "v2/bin/codeteam2"
    fake.write_text(f'#!/bin/sh\nprintf "%s|%s\\n" "$*" "${{{env_name("CODETEAM_MAIL_FORWARDED")}-}}" >> "$NOTES"\n')
    fake.chmod(0o755)
    return tool / "bin/codeteam-mail-forward"


@pytest.mark.parametrize("steps", [
    pytest.param([
        ("queue", "good", "success"),
        ("run", [], [], 0, 0),
        ("calls", 1),
        ("ssh-command", 1),
    ], id="queued-delivered"),
    pytest.param([
        ("queue", "bad", "failed"),
        ("run", ["queued-entry"], [], 0, 1),
        ("calls", 1),
        ("ssh-command", 1),
        ("outcome", "bad", "success"),
        ("run", [], [], 0, 1),
        ("calls", 2),
        ("ssh-command", 2),
    ], id="queued-failed-then-retry"),
    pytest.param([
        ("put", "a.json", "bad", "failed"),
        ("run", ["a.json"], [], 0, 1),
        ("calls", 1),
        ("run", ["a.json"], [], 0, 1),
        ("calls", 2),
    ], id="failed-kept"),
    pytest.param([
        ("put", "a.json", "bad", "failed"),
        ("put", "b.json", "good", "success"),
        ("run", ["a.json"], [], 0, 1),
    ], id="bad-does-not-hold-good"),
    pytest.param([
        ("put", "a.json", "bad", "failed"),
        ("put", "b.json", "good", "success"),
        ("run", ["a.json"], [], 0, 1),
        ("run", [], ["a.json"], 1, 1),
    ], id="refused-after-later-accepted"),
    pytest.param([
        ("put", "a.json", "bad", "failed"),
        ("run", ["a.json"], [], 0, 1),
        ("age", "a.json"),
        ("run", [], ["a.json"], 1, 1),
    ], id="refused-after-24h"),
    pytest.param([
        ("put", "a.json", "bad", "failed"),
        ("run", ["a.json"], [], 0, 1),
        ("outcome", "bad", "success"),
        ("run", [], [], 0, 1),
        ("put", "a.json", "bad", "failed"),
        ("run", ["a.json"], [], 1, 2),
    ], id="later-success"),
    pytest.param([
        ("put", "a.json", "bad", "failed"),
        ("put", "b.json", "other", "failed"),
        ("run", ["a.json", "b.json"], [], 1, 2),
        ("run", ["a.json", "b.json"], [], 1, 2),
    ], id="one-fault-line-per-entry"),
    pytest.param([
        ("seed-faults", 2),
        ("read-only-faults",),
        ("put", "a.json", "bad", "failed"),
        ("put", "b.json", "good", "success"),
        ("run", ["a.json"], [], 0, 2),
        ("forward-log", "fault line not written"),
    ], id="no-fault-line-no-notice"),
    pytest.param([
        ("put", "a.json", "bad", "plain"),
        ("run", [], ["a.json"], 1, 0),
    ], id="plain-refused"),
    pytest.param([
        ("put-no-program", "a.json", "bad"),
        ("put", "b.json", "good", "success"),
        ("run", [], ["a.json"], 1, 0),
        ("calls", 1),
    ], id="no-program-refused"),
])
def test_mail_forward_failed(forwarder, tmp_path, steps):
    home = tmp_path / "home"
    box = mail_outbox(home)
    box.mkdir(parents=True)
    hosts = mail_hosts(home)
    hosts.write_text(json.dumps({"machines": {"remote": {"ssh": "example-host"}}}))
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    outcomes = tmp_path / "outcomes"
    outcomes.mkdir()
    ssh = stubs / "ssh"
    ssh.write_text('''#!/bin/sh
printf '%s\\n' "$*" >> "$CALLS"
for last do :; done
case "$last" in
  *good*) key=good ;;
  *other*) key=other ;;
  *) key=bad ;;
esac
case "$(cat "$OUTCOMES/$key")" in
  failed) printf '%s\\n' '-> team sample (FAILED)'; exit 1 ;;
  plain) printf '%s\\n' 'refused'; exit 1 ;;
  success) exit 0 ;;
esac
''')
    ssh.chmod(0o755)
    notes = tmp_path / "notes"
    calls = tmp_path / "calls"
    faults = home / ".local/state/code-chi/tool-faults.log"
    env = dict(os.environ, HOME=str(home), PATH=f"{stubs}:/usr/bin:/bin",
               PYTHONNOUSERSITE="1", OUTCOMES=str(outcomes), NOTES=str(notes), CALLS=str(calls))
    env.pop("PYTHONPATH", None)
    env.pop(env_name("CODETEAM_MAIL_FORWARDED"), None)
    for step in steps:
        if step[0] == "queue":
            _, word, outcome = step
            (outcomes / word).write_text(outcome)
            route_env = dict(env, PYTHONPATH=str(ROOT / "lib"))
            args = ["say", str(home / "devlop/team-x/x.toml"), "general", word]
            result = subprocess.run(
                [sys.executable, "-c", "import json, sys; from dan.program.mail import mail_route; "
                 "mail_route().queue('remote', sys.argv[1], json.loads(sys.argv[2]))",
                 str(home / "devlop/bin/codeteam2"), json.dumps(args)],
                cwd=tmp_path, env=route_env, capture_output=True, text=True, timeout=30,
            )
            assert result.returncode == 0, result.stderr
            entries = list((home / ".local/state/codeteam/mail-outbox").glob("*.json"))
            assert len(entries) == 1
            queued_name = entries[0].name
            entry = json.loads(entries[0].read_text())
            assert sorted(entry) == ["args", "program", "queued", "to"]
            assert entry["program"] == "devlop/bin/codeteam2"
            expected = subprocess.run(
                [sys.executable, "-c", "import json, sys; from dan.team.mail_route import remote_command; "
                 "print(remote_command(json.load(open(sys.argv[1]))))", str(entries[0])],
                cwd=tmp_path, env=route_env, capture_output=True, text=True, timeout=30,
            )
            assert expected.returncode == 0, expected.stderr
            expected_call = "-o BatchMode=yes -o ConnectTimeout=10 example-host " + expected.stdout.rstrip("\n")
        elif step[0] == "put":
            _, name, word, outcome = step
            box.mkdir(parents=True, exist_ok=True)
            (box / name).write_text(json.dumps({
                "to": "remote", "program": "devlop/bin/codeteam2", "args": ["say", word],
            }))
            (outcomes / word).write_text(outcome)
        elif step[0] == "put-no-program":
            _, name, word = step
            box.mkdir(parents=True, exist_ok=True)
            (box / name).write_text(json.dumps({"to": "remote", "args": ["say", word]}))
        elif step[0] == "outcome":
            _, word, outcome = step
            (outcomes / word).write_text(outcome)
        elif step[0] == "age":
            marker = home / ".local/state/codeteam-mail-forward/failed" / step[1]
            data = json.loads(marker.read_text())
            data["first"] = time.time() - 25 * 60 * 60
            marker.write_text(json.dumps(data))
        elif step[0] == "seed-faults":
            faults.parent.mkdir(parents=True, exist_ok=True)
            fault = {
                "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "tool": "ccdan mail-forward", "version": "5.5", "reason": "forward-failed",
                "folder": str(home / ".local/state/codeteam/mail-outbox"), "minutes_lost": 0,
            }
            faults.write_text((json.dumps(fault) + "\n") * step[1])
        elif step[0] == "read-only-faults":
            faults.chmod(0o444)
        elif step[0] == "calls":
            assert len(calls.read_text().splitlines()) == step[1]
        elif step[0] == "ssh-command":
            assert calls.read_text().splitlines() == [expected_call] * step[1]
        elif step[0] == "forward-log":
            assert step[1] in (home / ".local/state/codeteam-mail-forward/forward.log").read_text()
        else:
            _, queued, refused, note_count, fault_count = step
            result = subprocess.run([sys.executable, str(forwarder)], env=env,
                                    capture_output=True, text=True, timeout=30)
            assert result.returncode == 0, result.stderr
            assert sorted(p.name for p in (home / ".local/state/codeteam/mail-outbox").glob("*.json")) == [
                queued_name if name == "queued-entry" else name for name in queued
            ]
            assert sorted(p.name for p in (home / ".local/state/codeteam/mail-outbox/refused").glob("*.json")) == refused
            note_lines = notes.read_text().splitlines() if notes.exists() else []
            assert len(note_lines) == note_count
            assert all(line.split()[:2] == ["say", str(forwarder.resolve().parents[1] / "teams/codeteam-jj.toml")]
                       for line in note_lines)
            assert all(line.split()[:5] == ["say", str(forwarder.resolve().parents[1] / "teams/codeteam-jj.toml"),
                                                "general", "ccdan", "NOTE"] for line in note_lines)
            assert all(line.split()[5] == ("Orc-Dan" if "forward-failed" in line else "creator")
                       for line in note_lines)
            outbox = home / ".local/state/codeteam/mail-outbox"
            assert all(line == f"say {forwarder.resolve().parents[1] / 'teams/codeteam-jj.toml'} general ccdan NOTE "
                               f"Orc-Dan fault forward-failed seen twice within 60 minutes, in {outbox} and {outbox}; "
                               f"owner Dan|1"
                       for line in note_lines if "forward-failed" in line)
            assert all(line.rsplit("|", 1)[1] == "1" for line in note_lines)
            fault_lines = faults.read_text().splitlines() if faults.exists() else []
            assert len(fault_lines) == fault_count
            for line in fault_lines:
                fault = json.loads(line)
                assert fault["tool"] == "ccdan mail-forward"
                assert fault["reason"] == "forward-failed"
                assert fault["folder"] == str(home / ".local/state/codeteam/mail-outbox")
