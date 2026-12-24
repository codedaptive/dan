"""Folder tests share one in-memory file store, command table and timeline per case."""
import sys
from types import SimpleNamespace

from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.git import FakeGit
from dan.fakes.proc import FakeProc
from dan.fakes.wuji import FakeWuji
from dan.model.process import Result


def g7_marker(ports: SimpleNamespace, state: str) -> dict:
    if state == "legacy":
        return {"g7_started": "then"}
    seconds, micros = divmod(ports.clock.now_ns() // 1000, 1_000_000)
    ports.proc.programs["g7-run"] = lambda call: (3600 if state == "live" else 0, Result(0, b"", b""))
    pid = ports.proc.spawn_detached(["g7-run"])
    return {"g7_started": "then", "g7_pid": pid, "g7_birth": f"{seconds}.{micros:06d}"}


def refuse(message, code=5):
    print(message, file=sys.stderr)
    raise SystemExit(code)


def folder_case(*roots, **services):
    clock = FakeClock(100)
    files = FakeFiles(*roots, clock=clock)
    return SimpleNamespace(emit=print, stderr=lambda: sys.stderr, environment=dict, clock=clock, files=files, proc=FakeProc(clock, files=files),
                           git_history=FakeGit(clock, files=files), history=SimpleNamespace(wuji=FakeWuji(clock)), env={}, die=refuse,
                           GATE=3, CONFLICT=2, **{"pid": 1, **services})
