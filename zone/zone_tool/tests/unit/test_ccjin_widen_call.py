import json
import os
import signal
from contextlib import contextmanager

import codeteam_jj

import pytest

from zone_tool.ccjin_widen_call import _files, _narrow, _request, _widen, ccjin_widen_call


@pytest.fixture(autouse=True)
def ccwuji_team(tmp_path, monkeypatch):
    """A team whose [land] history is ccwuji, with a team jj config file for the seams' config argument."""
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    config = tmp_path / "jj-config.toml"
    config.write_text("")
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setenv("JJ_CONFIG", str(config))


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
    ("run", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("narrow", ("docs/b.txt",)), ("unlock",)]),
    ("not-checked-out-paths", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("files", ("LICENSE", "validation/jin")), ("widen", ("LICENSE", "validation/jin/test.py")),
      ("run",), ("narrow", ("docs/b.txt", "LICENSE", "validation/jin/test.py")), ("unlock",)]),
    ("not-checked-out-path", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("files", ("LICENSE",)), ("widen", ("LICENSE",)), ("run",),
      ("narrow", ("docs/b.txt", "LICENSE")), ("unlock",)]),
    ("narrow-raises", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")),
      ("run",), ("narrow", ("docs/b.txt",)), ("unlock",)]),
    ("leftover", ["run", "pkg-test"], True,
     [("lock",), ("narrow", ("old.txt",)), ("checks",), ("files", ("docs/", "src/")),
      ("widen", ("docs/b.txt", "src/a.txt")), ("run",), ("narrow", ("docs/b.txt",)), ("unlock",)]),
    ("checks-broken", ["run", "pkg-test"], True, [("lock",), ("checks",), ("unlock",)]),
    ("checks-not-available", ["run", "pkg-test"], True, [("lock",), ("checks",), ("unlock",)]),
    ("widen-refused", ["run", "pkg-test"], True,
     [("lock",), ("checks",), ("files", ("docs/", "src/")), ("widen", ("docs/b.txt", "src/a.txt")), ("unlock",)]),
    ("command", ["run", "--", "python3", "test.py"], True, [("run",)]),
    ("status", ["status", "pkg-test"], True, [("status",)]),
    ("not-request", ["run", "pkg-test"], False, [("run",)]),
])
def test_ccjin_widen_call(tmp_path, case, words, is_request, expected, capsys, monkeypatch):
    (tmp_path / "gd").mkdir()
    (tmp_path / ".git").write_text(f"gitdir: {tmp_path / 'gd'}\n")
    (tmp_path / "gd/wuji-folder.json").write_text('{"kind":"request"}')
    state = tmp_path / "gd/codeteam-ccjin-widen.json"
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
            if case == "checks-broken":
                return {"verb": "checks", "error": "broken", "reason": "git: fatal: ls-files failed", "exit": 5}
            if case == "checks-not-available":
                return {"error": "not available", "tool": "git", "exit": 3}
            return {"checks": [{"id": "pkg-test", "covers": ["docs/", "src/"]},
                               {"id": "other", "covers": ["other/"]}]}
        assert args == words
        if case not in ("command", "status", "not-request"):
            assert state.exists()
        if case == "raises":
            raise RuntimeError("run failed")
        if case == "interrupt":
            raise KeyboardInterrupt()
        if case == "sigterm":
            os.kill(os.getpid(), signal.SIGTERM)
        if "not-checked-out-path" in case:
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
        if case == "widen-refused":
            raise codeteam_jj.JjError("ccwuji need busy: the lock join-zonetool.lock is held")
        if paths in (["LICENSE", "validation/jin/test.py"], ["LICENSE"]):
            return tuple(paths)
        return ("docs/b.txt",)

    def narrow(folder, paths):
        assert folder == tmp_path
        events.append(("narrow", tuple(paths)))
        if case == "narrow-raises":
            raise RuntimeError("narrow failed")

    previous_handler = signal.getsignal(signal.SIGTERM)
    wrapped = ccjin_widen_call(call, tmp_path, request=lambda folder: is_request,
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
    if case == "checks-broken":
        assert answer == {"verb": "checks", "error": "broken", "reason": "git: fatal: ls-files failed", "exit": 5}
    elif case == "checks-not-available":
        assert answer == {"error": "not available", "tool": "git", "exit": 3}
    elif case == "widen-refused":
        assert answer["verb"] == "run"
        assert answer["error"] == "broken"
        assert answer["exit"] == 2
        assert answer["reason"].startswith("request folder not widened for the run: ")
        assert "ccwuji need busy" in answer["reason"]
    elif case not in ("raises", "interrupt", "sigterm"):
        assert answer == ({"exit": 0, "retried": True} if "not-checked-out" in case else {"exit": 0})
    assert signal.getsignal(signal.SIGTERM) == previous_handler
    if case == "narrow-raises":
        assert json.loads(state.read_text()) == ["docs/b.txt"]
        assert len(capsys.readouterr().out.splitlines()) == 1
    else:
        assert not state.exists()


@pytest.mark.parametrize("kind,expected", [
    ("request", True), ("relative", True), ("zone", False), ("directory", False),
    ("missing", False), ("bad", False), ("no-record", False),
])
def test_request(tmp_path, monkeypatch, kind, expected):
    if kind == "directory":
        (tmp_path / ".git").mkdir()
    elif kind != "missing":
        gd = tmp_path / "gd"
        gd.mkdir()
        (tmp_path / ".git").write_text(f"gitdir: {'gd' if kind == 'relative' else gd}\n")
        if kind != "no-record":
            (gd / "wuji-folder.json").write_text("{" if kind == "bad" else json.dumps(
                {"kind": "request" if kind == "relative" else kind}))
    assert _request(tmp_path) is expected


@pytest.mark.parametrize("gained", [("docs/a", "docs/b"), ()])
def test_widen(tmp_path, monkeypatch, gained):
    calls = []
    monkeypatch.setattr(codeteam_jj, "widen_for_run", lambda folder, paths, *, config: calls.append((folder, paths)) or gained)
    assert _widen(tmp_path, ["docs/a", "docs/b"]) == gained
    assert calls == [(tmp_path, ["docs/a", "docs/b"])]


def test_narrow(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(codeteam_jj, "narrow_folder", lambda folder, *, config: calls.append(folder))
    _narrow(tmp_path, ["docs/a"])
    assert calls == [tmp_path]


@pytest.mark.parametrize("covers,expected", [
    (["docs/", "src/a.py", "*.md"], ["README.md", "docs/g.md", "src/a.py"]),
    (["pkg/*"], ["pkg/sub/a.py"]),
    (["*.md"], ["README.md"]),
    (["share/*.py"], ["share/a.py"]),
    (["*/a.py"], ["src/a.py", "share/a.py", "x/a.py/y"]),
    (["a[1]"], ["a[1]/x.py"]),
])
def test_files(tmp_path, monkeypatch, covers, expected):
    def file_list(folder, rev, *, config, **kwargs):
        assert (folder, rev, kwargs) == (tmp_path, "@", {})
        return ["README.md", "docs/g.md", "docsx/n.txt", "src/a.py", "src/b.py", "src/sub/a.py",
                "pkg/sub/a.py", "share/a.py", "share/claude-hooks/x.py", "x/a.py/y", "a[1]/x.py", "a1/y.py"]
    monkeypatch.setattr(codeteam_jj, "file_list", file_list)
    assert _files(tmp_path, covers) == expected
