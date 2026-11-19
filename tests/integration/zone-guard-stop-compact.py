#!/opt/homebrew/bin/python3 -u
"""zone-guard's stop hook runs compact-now when the handoff's last reply says 'Run /compact now', even when that reply
reaches the transcript after the hook has started (tessera's Kong, #6931, 2026-11-11: the reply was written about
150 ms after the turn ended and /compact never ran). The real hook runs as a subprocess with HOME, codeteam's home and
the codeteam command all in a temp folder; a writer thread adds the reply while the hook waits.

The hook starts compact-now detached (start_new_session, stdout and stderr to /dev/null), and the detached command
keeps the hook's stdin. So the hook reads its input from one end of a socket pair, and the test reads the other end
to its end: that comes only when every process holding the hook's end has exited, the detached command included.
The test waits on the processes, not on a clock."""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "share" / "claude-hooks" / "zone-guard.py"
SID = "s-1"


def record(kind, text):
    if kind == "user":
        return json.dumps({"type": "user", "message": {"content": text}}) + "\n"
    return json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}) + "\n"


SEED = tempfile.TemporaryDirectory(prefix="zone-stop-seed-", dir=ROOT)
SEED_ROOT = Path(SEED.name) / "seed"
(SEED_ROOT / "ct" / "run" / "ctx").mkdir(parents=True)
(SEED_ROOT / "ct" / "teams").mkdir()
(SEED_ROOT / "ct" / "teams" / "tessera.toml").write_text('product = "tessera"\n')
(SEED_ROOT / "t.jsonl").write_text(
    record("user", "[codeteam] #1 REQUEST") + record("assistant", "Writing the handoff now."))
(SEED_ROOT / "codeteam2").write_text('#!/bin/sh\nprintf "%s\\n" "$*" > "$FIXTURE_CALLED"\n')
(SEED_ROOT / "codeteam2").chmod(0o755)


def run_stop(late_reply, state, given=None):
    """Join the actual stop hook, transcript writer and detached command on a copied team.
    The turn's last reply is written late_reply seconds after it starts (None: before).
    Returns (compact-now called, state after)."""
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as folder:
        d = Path(folder) / "fixture"
        shutil.copytree(SEED_ROOT, d)
        home = d / "ct"
        called = d / "called"
        fake = d / "codeteam2"
        (home / "run" / "ctx" / "tessera-Kong.json").write_text(json.dumps(dict(state, session=SID)))
        tr = d / "t.jsonl"
        reply = record("assistant", "Filed.\n\nReady. Run /compact now.")
        if late_reply is None:
            with tr.open("a") as f:
                f.write(reply)

        def write_late():
            time.sleep(late_reply)
            with tr.open("a") as f:
                f.write(reply)
        writer = threading.Thread(target=write_late) if late_reply is not None else None
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
        env.update(HOME=str(d), CODETEAM_SESSION="Kong", CODETEAM_HOME=str(home),
                   CODETEAM_MANIFEST=str(home / "teams" / "tessera.toml"), CODETEAM_BIN=str(fake),
                   FIXTURE_CALLED=str(called))
        stdin = {"transcript_path": str(tr), "session_id": SID, "stop_hook_active": False}
        if given is not None:
            stdin["last_assistant_message"] = given
        if writer:
            writer.start()
        ours, hooks = socket.socketpair()
        with ours:
            ours.sendall(json.dumps(stdin).encode())
            ours.shutdown(socket.SHUT_WR)          # the hook reads its input to the end
            with hooks:
                subprocess.run([sys.executable, str(HOOK), "stop"], stdin=hooks, capture_output=True, env=env,
                               timeout=30)
            # Detached compact-now holds the hook's stdin until it exits: the end of ours is the child's exit.
            while ours.recv(4096):
                pass
        if writer:
            writer.join()
        return called.exists(), json.loads((home / "run" / "ctx" / "tessera-Kong.json").read_text())


def test_a_reply_already_written_runs_compact_now():
    called, state = run_stop(None, {"prompted": 1.0})
    assert called and state.get("compact_sent")


def test_a_reply_written_after_the_hook_starts_still_runs_compact_now():
    called, state = run_stop(0.6, {"prompted": 1.0})
    assert called and state.get("compact_sent"), state


def test_the_reply_given_in_the_hook_input_is_enough():
    called, _ = run_stop(5.0, {"prompted": 1.0}, given="Ready. Run /compact now.")
    assert called


def test_no_prompt_no_compact():
    called, _ = run_stop(None, {})
    assert not called


def test_compact_runs_once():
    called, _ = run_stop(None, {"prompted": 1.0, "compact_sent": 2.0})
    assert not called


if __name__ == "__main__":
    import inspect
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and inspect.isfunction(fn):
            try:
                fn()
                print(f"  PASS {name}")
            except Exception as ex:          # report every case, then fail once
                failed += 1
                print(f"  FAIL {name}: {type(ex).__name__}: {ex}")
    print("all passed" if not failed else f"{failed} failed")
    raise SystemExit(1 if failed else 0)
