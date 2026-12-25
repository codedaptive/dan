# codechi:test zit
"""The history facade's folder verbs, against a fake runner: add_request_folder for one zone,
widen_folder adding only the paths a ccwuji folder's checkout and request record leave uncovered, and remove_folder
refusing a name two folders share."""
import json
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.model.errors import JjError, WujiRecordFault
from dan.paths.wuji import GIT
from dan.team.constants import CT_HOME
from dan.testing.wujiflow import observed_lock

CCWUJI = str(Path.home() / ".local/bin/ccwuji")


@pytest.mark.parametrize("scenario", [
    pytest.param("under-budget", id="under-budget"),
    pytest.param("over-budget", id="over-budget"),
    pytest.param("refused-need", id="refused-need"),
    pytest.param("git-retry-ok", id="git-retry-ok"),
    pytest.param("git-twice-removed", id="git-twice-removed"),
    pytest.param("git-twice-remove-fails", id="git-twice-remove-fails"),
    pytest.param("no-wait", id="no-wait"),
    pytest.param("default-waits", id="default-waits"),
])
def test_add_request_folder(wire, tmp_path, monkeypatch, scenario):
    manifest = tmp_path / "team.toml"
    wire.files.write_text(manifest, '[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    wire.files.ensure_folder(tmp_path / ".jj")
    folder, zone_folder = tmp_path / "folder", tmp_path / "zone-folder"
    paths = (["src", "lib"] if scenario == "under-budget" else
             [f"{i:04d}-" + "x" * 55 for i in range(1077)])
    first, remaining = (paths, []) if scenario == "under-budget" else (paths[:1074], paths[1074:])
    events, sleeps = [], []
    monkeypatch.setattr(wire.clock, "sleep", sleeps.append)
    busy = {"verb": "need", "ok": False, "outcome": "busy", "exit": 4,
            "lines": [f"the lock {tmp_path}/.git/wuji/locks/folders.lock is held by pid 123"]}
    refused = {"verb": "need", "ok": False, "outcome": "refused", "exit": 3, "lines": ["blocked"]}
    git_failed = {"verb": "need", "ok": False, "outcome": "failed", "exit": 5,
                  "lines": ["git: no exit code: git could not be run"]}
    git_refused = {"verb": "need", "ok": False, "outcome": "refused", "exit": 3,
                   "lines": ["git: no exit code: git could not be run"]}

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        if argv[0] == "make":
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        if argv[1] == "ls-tree":
            return SimpleNamespace(returncode=0, stdout="\0".join(paths) + "\0", stderr="")
        if "--version" in argv:
            answer = {"verb": "version", "ok": True, "version": "0.9.4"}
        elif argv[1:3] == ["folder", "remove"]:
            answer = ({"verb": "folder", "ok": False, "outcome": "refused", "exit": 3,
                       "lines": ["remove blocked"]} if scenario == "git-twice-remove-fails" else
                      {"verb": "folder", "ok": True, "outcome": "removed"})
        elif argv[1] == "folder":
            answer = {"verb": "folder", "ok": True, "outcome": "made"}
        elif scenario.startswith("git-") and argv[2] == remaining[0] and (
                attempt := events.count((list(argv), str(kw["cwd"])))) <= 2:
            answer = git_failed if attempt == 1 else (
                {"verb": "need", "ok": True, "outcome": "added"} if scenario == "git-retry-ok" else git_refused)
        elif scenario == "refused-need" and argv[2] == remaining[1]:
            answer = refused
        elif scenario in ("no-wait", "default-waits") and argv[2] == remaining[0] and events.count(
                (list(argv), str(kw["cwd"]))) == 1:
            answer = busy
        else:
            answer = {"verb": "need", "ok": True, "outcome": "added"}
        return SimpleNamespace(returncode=answer.get("exit", 0), stdout=json.dumps(answer), stderr="")

    options = {"wait": False} if scenario == "no-wait" else {}
    error = None
    try:
        wire(run).add_request_folder(tmp_path, zone_folder, folder, "name", "zone/a", paths, lock=partial(observed_lock, []), **options)
    except (JjError, TypeError) as caught:
        error = caught

    expected = [([CCWUJI, "--version", "--json"], str(tmp_path)),
                ([GIT, "ls-tree", "-r", "--name-only", "-z", "zone/a"], str(tmp_path)),
                ([CCWUJI, "folder", "request", "a", "name", str(folder), "--paths", *first,
                  "--json", "--actor", "codeteam-land"], str(tmp_path))]
    needed = remaining[:2] if scenario == "refused-need" else remaining[:1] if scenario == "no-wait" else remaining
    if scenario in ("default-waits", "git-retry-ok"):
        needed = remaining[:1] + remaining
    elif scenario in ("git-twice-removed", "git-twice-remove-fails"):
        needed = remaining[:1] * 2
    expected += [([CCWUJI, "need", path, "--json"], str(folder)) for path in needed]
    if scenario in ("git-twice-removed", "git-twice-remove-fails"):
        expected.extend([(["make", "-C", str(folder), "-f", str(CT_HOME / "zone" / "zone.mk"), "zone-clean"],
                          str(folder)),
                         ([CCWUJI, "folder", "remove", str(folder), "--drop", "--json", "--actor", "codeteam-land"],
                          str(tmp_path))])
    assert events == expected
    assert sleeps == ([5] if scenario == "default-waits" else [])
    if scenario in ("refused-need", "no-wait", "git-twice-removed", "git-twice-remove-fails"):
        assert isinstance(error, JjError)
        if scenario == "refused-need":
            assert remaining[1] in str(error)
            assert str(folder) in str(error)
        elif scenario.startswith("git-"):
            assert str(error).startswith(f"ccwuji need {remaining[0]} failed twice because git could not be run")
            assert error.answer == git_refused
            if scenario == "git-twice-removed":
                assert "was removed" in str(error)
            if scenario == "git-twice-remove-fails":
                assert "remove blocked" in str(error)
                assert str(folder) in str(error)
    else:
        assert error is None


@pytest.mark.parametrize("tree,paths,first,needed,failed", [
    pytest.param(["a/1", "a/2"], ["a/1", "a/2"], ["a"], [], False, id="full-folder"),
    pytest.param(["a/1", "a/2", "a/3"], ["a/1", "a/2"], ["a/1", "a/2"], [], False, id="partial"),
    pytest.param(["a/1", "a/2"], ["a/1", "a", "a/2", "a"], ["a"], [], False, id="listed-parent"),
    pytest.param(["a/1", "a/2", "b/1", "b/2"], ["b/1", "outside", "a/1", "b/2", "a/2"],
                 ["b", "outside", "a"], [], False, id="stable-order"),
    pytest.param(["a/b/1", "a/b/2", "a/c/1"], ["a/b/1", "a/c/1", "a/b/2"],
                 ["a"], [], False, id="nested"),
    pytest.param(["one", "two"], ["one", "two"], ["one", "two"], [], False, id="root-files"),
    pytest.param(["a/1", "a/2"], ["a/1", "a/2", "a/3"], ["a", "a/3"], [], False, id="not-in-tree"),
    pytest.param(["a/1", "a/2"], ["a/1", "a/2"], ["a/1", "a/2"], [], True, id="read-failed"),
    pytest.param(None, None, None, None, False, id="hooks-sized"),
])
def test_add_request_folder_collapse(wire, tmp_path, monkeypatch, tree, paths, first, needed, failed):
    manifest = tmp_path / "team.toml"
    wire.files.write_text(manifest, '[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    folder = tmp_path / "folder"
    if tree is None:
        # x stays files (the tree has x/extra) and fills the first argv batch; c's 925 files collapse to "c".
        x = [f"x/{i:04d}-" + "x" * 53 for i in range(1075)]
        c = [f"c/{i:04d}-" + "x" * 53 for i in range(925)]
        tree, paths, first, needed = [*x, "x/extra", *c], [*x, *c], x[:1074], [x[1074], "c"]
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        if argv[1] == "ls-tree":
            return SimpleNamespace(returncode=int(failed), stdout="\0".join(tree) + "\0", stderr="failed" if failed else "")
        answer = ({"verb": "version", "ok": True, "version": "0.9.4"} if "--version" in argv else
                  {"verb": argv[1], "ok": True, "outcome": "made"})
        return SimpleNamespace(returncode=0, stdout=json.dumps(answer), stderr="")

    wire(run).add_request_folder(tmp_path, tmp_path / "zone", folder, "name", "zone/a", paths, lock=partial(observed_lock, []))
    request = ([CCWUJI, "folder", "request", "a", "name", str(folder), "--paths", *first,
                "--json", "--actor", "codeteam-land"], str(tmp_path))
    needs = [([CCWUJI, "need", path, "--json"], str(folder)) for path in needed]
    assert [event for event in events if event[0][1:3] == ["folder", "request"]] == [request]
    assert [event for event in events if event[0][1] == "need"] == needs
    assert events == [([CCWUJI, "--version", "--json"], str(tmp_path)),
                      ([GIT, "ls-tree", "-r", "--name-only", "-z", "zone/a"], str(tmp_path)), request, *needs]


@pytest.mark.parametrize("refused,waits", [
    pytest.param("folder", False, id="no-wait-folder"),
    pytest.param("version", False, id="no-wait-version"),
    pytest.param("folder", True, id="default-waits"),
])
def test_add_zone_folder_wait(wire, tmp_path, monkeypatch, refused, waits):
    manifest = tmp_path / "team.toml"
    wire.files.write_text(manifest, '[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    wire.files.ensure_folder(tmp_path / ".jj")
    folder = tmp_path / "folder"
    refusal = {
        "verb": refused, "ok": False, "outcome": "busy", "exit": 4,
        "next": "repeat the same command later",
        "lines": [f"the lock {tmp_path}/.git/wuji/locks/folders.lock is held by pid 78284 on bob-mbpm "
                  "for op held-by-test since 1796817662 (unix seconds); nothing ran"],
        "owner": "pid 78284 on bob-mbpm", "holder_pid": 78284, "holder_host": "bob-mbpm",
        "holder_key": "held-by-test", "since": 1796817662,
    }
    calls, sleeps = [], []
    monkeypatch.setattr(wire.clock, "sleep", sleeps.append)
    version = [CCWUJI, "--version", "--json"]
    zone = [CCWUJI, "folder", "zone", "a", str(folder), "--json", "--actor", "codeteam-land"]

    def run(argv, **kw):
        calls.append(list(argv))
        verb = "version" if "--version" in argv else "folder"
        if verb == refused and calls.count(list(argv)) == 1:
            return SimpleNamespace(returncode=4, stdout=json.dumps(refusal), stderr="")
        answer = {"verb": "version", "ok": True, "version": "0.9.4"} if verb == "version" else {
            "verb": "folder", "ok": True, "outcome": "made"}
        return SimpleNamespace(returncode=0, stdout=json.dumps(answer), stderr="")

    kwargs = {} if waits else {"wait": False}
    if waits:
        assert wire(run).add_zone_folder(tmp_path, folder, "name", "zone/a", ["src"], **kwargs) is None
    else:
        with pytest.raises(JjError) as caught:
            wire(run).add_zone_folder(tmp_path, folder, "name", "zone/a", ["src"], **kwargs)
        assert caught.value.answer == refusal
    assert calls == ([version, zone, zone] if waits else [version] if refused == "version" else [version, zone])
    assert sleeps == ([5] if waits else [])


@pytest.mark.parametrize("has_jj,sparse,listing,paths,added,record", [
    pytest.param(True, True, "src\n", ["src", "lib"], ("lib",), None, id="ccwuji-jj-entry-ignored"),
    pytest.param(False, True, "src/\n", ["src", "lib", "docs"], ("lib", "docs"), None, id="ccwuji-missing-in-order"),
    pytest.param(False, True, "src/\nlib\n", ["src", "lib"], (), None, id="ccwuji-nothing-missing"),
    pytest.param(False, False, "", ["src", "lib"], (), None, id="ccwuji-whole-tree"),
    pytest.param(False, True, "a\ntools\n", ["Cargo.lock", "a/x.txt", "tools/AGENTS.md", "a/y.txt", "b/w.txt"],
                 ("a/y.txt", "b/w.txt"), {"kind": "request", "zone": "a",
                                          "work_order_paths": ["Cargo.lock", "a/x.txt"],
                                          "needed_paths": ["tools/AGENTS.md"]}, id="recorded-cone"),
    pytest.param(False, True, "a\ntools\n", ["Cargo.lock", "a/x.txt", "tools/AGENTS.md", "a/y.txt", "b/w.txt"],
                 ("Cargo.lock", "a/x.txt", "tools/AGENTS.md", "a/y.txt", "b/w.txt"), {}, id="missing-record"),
    pytest.param(False, True, "a\ntools\n", ["Cargo.lock"], "Expecting", "{not json", id="corrupt-json"),
    pytest.param(False, True, "a\ntools\n", ["Cargo.lock"], "work_order_paths is not a list",
                 {"kind": "request", "zone": "a", "work_order_paths": "Cargo.lock", "needed_paths": []},
                 id="corrupt-paths-type"),
    pytest.param(False, True, "a\ntools\n", ["Cargo.lock"], "kind",
                 {"zone": "a", "work_order_paths": [], "needed_paths": []}, id="record-without-kind"),
    pytest.param(False, True, "a\ntools\n", ["Cargo.lock"], "Is a directory", True, id="unreadable-record"),
])
def test_widen_folder(wire, tmp_path, monkeypatch, has_jj, sparse, listing, paths, added, record):
    manifest = tmp_path / "team.toml"
    wire.files.write_text(manifest, '[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    if has_jj:
        wire.files.ensure_folder(tmp_path / ".jj")
    if record is not None:
        wire.files.ensure_folder(tmp_path / "git-dir")
        wire.files.write_text(tmp_path / ".git", "gitdir: git-dir\n")
        wire.files.write_text(tmp_path / "Cargo.lock", "lock\n")
        if record is True:
            wire.files.ensure_folder(tmp_path / "git-dir/wuji-folder.json")
        elif record:
            wire.files.write_text(tmp_path / "git-dir/wuji-folder.json",
                                  record if isinstance(record, str) else json.dumps(record))
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        if argv[1:] == ["config", "--get", "core.sparseCheckout"]:
            return SimpleNamespace(returncode=0 if sparse else 1, stdout="true\n" if sparse else "", stderr="")
        output = listing if "list" in argv else "req/a/name\n" if "--show-current" in argv else (
            json.dumps({"verb": "need", "ok": True, "outcome": "added"}) if argv[0] == CCWUJI else "jj 0.47.1\n")
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    if isinstance(added, str):
        with pytest.raises(WujiRecordFault) as caught:
            wire(run).widen_folder(tmp_path, paths)
        assert isinstance(caught.value, JjError)
        assert Path(caught.value.path) == tmp_path / "git-dir/wuji-folder.json"
        assert added in caught.value.reason
        assert all(argv[0] != CCWUJI for argv, _ in events)
        return
    assert wire(run).widen_folder(tmp_path, paths) == added
    assert events == [([GIT, "branch", "--show-current"], str(tmp_path)),
                      ([GIT, "config", "--get", "core.sparseCheckout"], str(tmp_path)),
                      *([([GIT, "sparse-checkout", "list"], str(tmp_path))] if sparse else []),
                      *[([CCWUJI, "need", path, "--json"], str(tmp_path)) for path in added]]


@pytest.mark.parametrize("branch,waits", [
    pytest.param("zone/a", False, id="no-wait-zone"),
    pytest.param("req/a/name", False, id="no-wait-need"),
    pytest.param("req/a/name", True, id="default-waits-need"),
])
def test_widen_folder_wait(wire, tmp_path, monkeypatch, branch, waits):
    manifest = tmp_path / "team.toml"
    wire.files.write_text(manifest, '[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    verb = "folder" if branch == "zone/a" else "need"
    refusal = {
        "verb": verb, "ok": False, "outcome": "busy", "exit": 4,
        "next": "repeat the same command later",
        "lines": [f"the lock {tmp_path}/.git/wuji/locks/folders.lock is held by pid 78284 on bob-mbpm "
                  "for op held-by-test since 1796817662 (unix seconds); nothing ran"],
        "owner": "pid 78284 on bob-mbpm", "holder_pid": 78284, "holder_host": "bob-mbpm",
        "holder_key": "held-by-test", "since": 1796817662,
    }
    calls, sleeps = [], []
    monkeypatch.setattr(wire.clock, "sleep", sleeps.append)
    command = ([CCWUJI, "folder", "refresh", str(tmp_path), "--json", "--actor", "codeteam-land"]
               if verb == "folder" else [CCWUJI, "need", "lib", "--json"])

    def run(argv, **kw):
        if argv[0] == CCWUJI:
            calls.append(list(argv))
            answer = refusal if len(calls) == 1 else {"verb": verb, "ok": True, "outcome": "added"}
            return SimpleNamespace(returncode=4 if len(calls) == 1 else 0, stdout=json.dumps(answer), stderr="")
        if argv[1:] == ["branch", "--show-current"]:
            output = branch + "\n"
        elif argv[1:] == ["config", "--get", "core.sparseCheckout"]:
            output = "true\n"
        else:
            assert argv[1:] == ["sparse-checkout", "list"]
            output = "src/\n"
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    kwargs = {} if waits else {"wait": False}
    if waits:
        assert wire(run).widen_folder(tmp_path, ["src", "lib"], **kwargs) == ("lib",)
    else:
        with pytest.raises(JjError) as caught:
            wire(run).widen_folder(tmp_path, ["src", "lib"], **kwargs)
        assert caught.value.answer == refusal
    assert calls == ([command, command] if waits else [command])
    assert sleeps == ([5] if waits else [])


@pytest.mark.parametrize("found", [
    pytest.param(1, id="ccwuji-request"),
    pytest.param(2, id="ccwuji-two-zones"),
])
def test_remove_folder(wire, tmp_path, monkeypatch, found):
    manifest = tmp_path / "team.toml"
    wire.files.write_text(manifest, '[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    folder = tmp_path / "request"
    listing = f"worktree {tmp_path}\nHEAD 123\nbranch refs/heads/main\n\n"
    if found:
        listing += f"worktree {folder}\nHEAD 456\nbranch refs/heads/req/a/name\n\n"
    if found == 2:
        listing += f"worktree {tmp_path / 'other'}\nHEAD 789\nbranch refs/heads/req/b/name\n\n"
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        output = listing if argv[0] == GIT else (json.dumps({"verb": "folder", "ok": True, "outcome": "removed"})
                                                 if argv[0] == CCWUJI else "jj 0.47.1\n")
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    git = [([GIT, "worktree", "list", "--porcelain"], str(tmp_path))]
    if found == 2:
        with pytest.raises(JjError) as caught:
            wire(run).remove_folder(tmp_path, "name")
        assert str(folder) in str(caught.value) and str(tmp_path / "other") in str(caught.value)
        assert events == git
        return
    wire(run).remove_folder(tmp_path, "name")
    assert events == git + [([CCWUJI, "folder", "remove", str(folder), "--json", "--actor", "codeteam-land"],
                             str(tmp_path))]
