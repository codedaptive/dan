import json
import os
import signal
from contextlib import contextmanager

import codeteam_jj

import pytest

from zone_tool.ccjin_widen_call import ccjin_widen_call


@pytest.mark.parametrize("case,words,is_request,expected", [
    ("ids", ["run", "pkg-test", "--failed"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("narrow", ("docs/b.txt",)), ("unlock",)]),
    ("raises", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("narrow", ("docs/b.txt",)), ("unlock",)]),
    ("interrupt", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("narrow", ("docs/b.txt",)), ("unlock",)]),
    ("sigterm", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("narrow", ("docs/b.txt",)), ("unlock",)]),
    ("ccwuji", ["run", "pkg-test"], True, [("run",)]),
    ("narrow-raises", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("narrow", ("docs/b.txt",)), ("unlock",)]),
    ("leftover", ["run", "pkg-test"], True,
     [("lock",), ("narrow", ("old.txt",)), ("checks",), ("files", ("docs/", "src/")),
      ("widen", ("docs/b.txt", "src/a.txt")), ("run",), ("narrow", ("docs/b.txt",)), ("unlock",)]),
    ("not-checked-out-paths", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("files", ("LICENSE", "validation/jin")), ("widen", ("LICENSE", "validation/jin/test.py")),
      ("run",), ("narrow", ("docs/b.txt", "LICENSE", "validation/jin/test.py")), ("unlock",)]),
    ("not-checked-out-path", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("files", ("LICENSE",)), ("widen", ("LICENSE",)), ("run",),
      ("narrow", ("docs/b.txt", "LICENSE")), ("unlock",)]),
    ("command", ["run", "--", "python3", "test.py"], True, [("run",)]),
    ("status", ["status", "pkg-test"], True, [("status",)]),
    ("not-request", ["run", "pkg-test"], False, [("run",)]),
])
def test_ccjin_widen_call(tmp_path, case, words, is_request, expected, capsys, monkeypatch):
    (tmp_path / ".jj").mkdir()
    state = tmp_path / ".jj" / "codeteam-ccjin-widen.json"
    if case == "leftover":
        state.write_text(json.dumps(["old.txt"]))
    events = []

    @contextmanager
    def lock(folder):
        assert folder == tmp_path
        events.append(("lock",))
        try:
            yield
        finally:
            events.append(("unlock",))

    def call(root, args):
        assert root == tmp_path
        events.append((args[0],))
        if args == ["checks"]:
            return {"checks": [{"id": "pkg-test", "covers": ["docs/", "src/"]},
                               {"id": "other", "covers": ["other/"]}]}
        assert args == words
        if case in ("ids", "raises", "interrupt", "sigterm", "narrow-raises", "leftover"):
            assert state.exists()
        if case == "raises":
            raise RuntimeError("run failed")
        if case == "interrupt":
            raise KeyboardInterrupt()
        if case == "sigterm":
            os.kill(os.getpid(), signal.SIGTERM)
        if case in ("not-checked-out-paths", "not-checked-out-path"):
            if events.count(("run",)) == 1:
                detail = {"paths": ["LICENSE", "validation/jin"]} if case.endswith("paths") else {"path": "LICENSE"}
                return {"verb": "run", "error": "not checked out", "exit": 2, **detail}
            return {"exit": 0, "retried": True}
        return {"exit": 0}

    def files(folder, covers):
        assert folder == tmp_path
        events.append(("files", tuple(covers)))
        if covers == ["LICENSE", "validation/jin"]:
            return ["LICENSE", "validation/jin/test.py"]
        if covers == ["LICENSE"]:
            return []
        return ["docs/b.txt", "src/a.txt"]

    def widen(folder, paths):
        assert folder == tmp_path
        events.append(("widen", tuple(paths)))
        if paths in (["LICENSE", "validation/jin/test.py"], ["LICENSE"]):
            return tuple(paths)
        return ("docs/b.txt",)

    def narrow(folder, paths):
        assert folder == tmp_path
        events.append(("narrow", tuple(paths)))
        if case == "narrow-raises":
            raise RuntimeError("narrow failed")

    monkeypatch.setattr(codeteam_jj, "history", lambda: "ccwuji")
    monkeypatch.setattr(codeteam_jj, "widen_state", lambda folder: {"paths": ["added"]})
    previous_handler = signal.getsignal(signal.SIGTERM)
    wrapped = ccjin_widen_call(call, tmp_path, request=None if case == "ccwuji" else lambda folder: is_request,
                               files=files, widen=widen, narrow=narrow, lock=lock)
    if case == "raises":
        with pytest.raises(RuntimeError, match="run failed"):
            wrapped(tmp_path, words)
    elif case in ("interrupt", "sigterm"):
        with pytest.raises(KeyboardInterrupt):
            wrapped(tmp_path, words)
    else:
        answer = wrapped(tmp_path, words)
    assert events == expected
    if case not in ("raises", "interrupt", "sigterm"):
        assert answer == ({"exit": 0, "retried": True} if case.startswith("not-checked-out") else {"exit": 0})
    assert signal.getsignal(signal.SIGTERM) == previous_handler
    if case == "narrow-raises":
        assert json.loads(state.read_text()) == ["docs/b.txt"]
        assert len(capsys.readouterr().out.splitlines()) == 1
    else:
        assert not state.exists()
