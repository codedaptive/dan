import json
import os
import socket
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[3]
HOOK = ROOT / "share/claude-hooks/zone-guard.py"
REPORT = "### Learned — true\nFact\n### Learned — false\nNo\n### Completed\nDone\n### Pending\nNext"
REFOCUS = '<command-message>refocus</command-message>\n<command-name>/refocus</command-name>'
SID = "s-1"


def user(content, **fields):
    return {"type": "user", "message": {"role": "user", "content": content}, **fields}


def assistant(text):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}


class StopFixture:
    def __init__(self, root, state):
        self.home = root / "ct"
        (self.home / "run/ctx").mkdir(parents=True)
        (self.home / "teams").mkdir()
        self.manifest = self.home / "teams/tessera.toml"
        self.manifest.write_text('product = "tessera"\n')
        self.state = self.home / "run/ctx/tessera-Kong.json"
        self.state.write_text(json.dumps({**state, "session": SID}))
        self.transcript = root / "t.jsonl"
        self.transcript.write_text("")
        self.called = root / "called"
        fake = root / "codeteam2"
        fake.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$FIXTURE_CALLED"\n')
        fake.chmod(0o755)
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
        self.env.update(HOME=str(root), CODETEAM_SESSION="Kong", CODETEAM_HOME=str(self.home),
                        CODETEAM_MANIFEST=str(self.manifest), CODETEAM_BIN=str(fake),
                        FIXTURE_CALLED=str(self.called))

    def append(self, *records):
        with self.transcript.open("a") as stream:
            for record in records:
                stream.write(json.dumps(record) + "\n")

    def stop(self, reply):
        data = {"transcript_path": str(self.transcript), "session_id": SID,
                "stop_hook_active": False, "last_assistant_message": reply}
        ours, hooks = socket.socketpair()
        with ours:
            ours.sendall(json.dumps(data).encode())
            ours.shutdown(socket.SHUT_WR)
            with hooks:
                result = subprocess.run([sys.executable, str(HOOK), "stop"], stdin=hooks,
                                        capture_output=True, env=self.env, timeout=30)
            while ours.recv(4096):
                pass
        assert result.returncode == 0, result.stderr.decode()

    def calls(self):
        return self.called.read_text().splitlines() if self.called.exists() else []

    def saved(self):
        return json.loads(self.state.read_text())


@pytest.fixture
def fixture(tmp_path):
    return StopFixture(tmp_path, {"prompted": 1.0})


def test_report_handoff_then_compact(fixture):
    fixture.append(user("[codeteam] #1 REQUEST refocus"), assistant(REPORT))
    fixture.stop(REPORT)
    assert fixture.calls() == [f"say {fixture.manifest} Kong codeteam RUNTIME Kong /prepare-for-compact"]
    assert fixture.saved().get("handoff_sent")

    reply = "Filed at ledger.\n\nReady. Run /compact now."
    fixture.append(user("[codeteam] #2 REQUEST /prepare-for-compact"), assistant(reply))
    fixture.stop(reply)
    assert fixture.calls() == [f"say {fixture.manifest} Kong codeteam RUNTIME Kong /prepare-for-compact",
                               f"compact-now {fixture.manifest} Kong {fixture.transcript}"]
    assert fixture.saved().get("compact_sent")


def test_second_report_in_same_round_does_not_send_again(tmp_path):
    fixture = StopFixture(tmp_path, {"prompted": 1.0, "handoff_sent": 2.0})
    fixture.append(user("[codeteam] #1 REQUEST refocus"), assistant(REPORT))
    fixture.stop(REPORT)
    assert fixture.calls() == []
    assert fixture.saved()["handoff_sent"] == 2.0


def test_ordinary_reply_after_prompt_sends_nothing(fixture):
    fixture.append(user("[codeteam] #1 REQUEST refocus"), assistant("Still working."))
    fixture.stop("Still working.")
    assert fixture.calls() == []
    assert not fixture.saved().get("handoff_sent")
    assert not fixture.saved().get("compact_sent")


def test_typed_refocus_with_meta_expansion_sends_nothing(fixture):
    fixture.append(user(REFOCUS),
                   user([{"type": "text", "text": "Base directory for this skill: refocus\n\n# Refocus"}],
                        isMeta=True), assistant(REPORT))
    fixture.stop(REPORT)
    assert fixture.calls() == []
    assert not fixture.saved().get("handoff_sent")
