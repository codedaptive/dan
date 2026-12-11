"""The history facade's folder verbs, against a fake runner: add_request_folder for one zone,
widen_folder adding only the paths a ccwuji folder's checkout and request record leave uncovered, and remove_folder
refusing a name two folders share."""
import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

# configured_environment is autouse: importing it sets the caller's environment marker for every test here.
from test_codeteam_jj import configured_environment, fake_lock, jj, load_jj  # noqa: F401


GIT = "/opt/homebrew/bin/git"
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
def test_add_request_folder(jj, tmp_path, monkeypatch, scenario):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / ".jj").mkdir()
    folder, zone_folder = tmp_path / "folder", tmp_path / "zone-folder"
    # Each long path costs 61 argv bytes; 1,074 fit in 65,536 bytes, but 1,075 do not.
    paths = (["src", "lib"] if scenario == "under-budget" else
             [f"{i:04d}-" + "x" * 55 for i in range(2000)])
    first, remaining = (paths, []) if scenario == "under-budget" else (paths[:1074], paths[1074:])
    events, sleeps = [], []
    monkeypatch.setattr(time, "sleep", sleeps.append)
    busy = {"verb": "need", "ok": False, "outcome": "busy", "exit": 4,
            "lines": [f"the lock {tmp_path}/.git/wuji/locks/folders.lock is held by pid 123"]}
    refused = {"verb": "need", "ok": False, "outcome": "refused", "exit": 3, "lines": ["blocked"]}
    git_failed = {"verb": "need", "ok": False, "outcome": "failed", "exit": 5,
                  "lines": ["git: no exit code: git could not be run"]}
    git_refused = {"verb": "need", "ok": False, "outcome": "refused", "exit": 3,
                   "lines": ["git: no exit code: git could not be run"]}

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        if "--version" in argv:
            answer = {"verb": "version", "ok": True, "version": "0.9.3"}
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
        jj.add_request_folder(tmp_path, zone_folder, folder, "name", "zone/a", paths,
                              run=run, lock=fake_lock([]), **options)
    except (jj.JjError, TypeError) as caught:
        error = caught

    expected = [([CCWUJI, "--version", "--json"], str(tmp_path)),
                ([CCWUJI, "folder", "request", "a", "name", str(folder), "--paths", *first,
                  "--json", "--actor", "codeteam-land"], str(tmp_path))]
    needed = remaining[:2] if scenario == "refused-need" else remaining[:1] if scenario == "no-wait" else remaining
    if scenario in ("default-waits", "git-retry-ok"):
        needed = remaining[:1] + remaining
    elif scenario in ("git-twice-removed", "git-twice-remove-fails"):
        needed = remaining[:1] * 2
    expected += [([CCWUJI, "need", path, "--json"], str(folder)) for path in needed]
    if scenario in ("git-twice-removed", "git-twice-remove-fails"):
        expected.append(([CCWUJI, "folder", "remove", str(folder), "--drop", "--json", "--actor", "codeteam-land"],
                         str(tmp_path)))
    assert events == expected
    assert sleeps == ([5] if scenario == "default-waits" else [])
    if scenario in ("refused-need", "no-wait", "git-twice-removed", "git-twice-remove-fails"):
        assert isinstance(error, jj.JjError)
        if scenario == "refused-need":
            assert remaining[1] in str(error)
            assert str(folder) in str(error)
        elif scenario.startswith("git-"):
            assert remaining[0] in str(error)
            assert "git could not be run" in str(error)
            assert error.answer == git_refused
            if scenario == "git-twice-removed":
                assert "was removed" in str(error)
            if scenario == "git-twice-remove-fails":
                assert "remove blocked" in str(error)
                assert str(folder) in str(error)
    else:
        assert error is None


@pytest.mark.parametrize("refused,waits", [
    pytest.param("folder", False, id="no-wait-folder"),
    pytest.param("version", False, id="no-wait-version"),
    pytest.param("folder", True, id="default-waits"),
])
def test_add_zone_folder_wait(jj, tmp_path, monkeypatch, refused, waits):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / ".jj").mkdir()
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
    monkeypatch.setattr(time, "sleep", sleeps.append)
    version = [CCWUJI, "--version", "--json"]
    zone = [CCWUJI, "folder", "zone", "a", str(folder), "--json", "--actor", "codeteam-land"]

    def run(argv, **kw):
        calls.append(list(argv))
        verb = "version" if "--version" in argv else "folder"
        if verb == refused and calls.count(list(argv)) == 1:
            return SimpleNamespace(returncode=4, stdout=json.dumps(refusal), stderr="")
        answer = {"verb": "version", "ok": True, "version": "0.9.3"} if verb == "version" else {
            "verb": "folder", "ok": True, "outcome": "made"}
        return SimpleNamespace(returncode=0, stdout=json.dumps(answer), stderr="")

    kwargs = {} if waits else {"wait": False}
    if waits:
        assert jj.add_zone_folder(tmp_path, folder, "name", "zone/a", ["src"],
                                  run=run, **kwargs) is None
    else:
        with pytest.raises(jj.JjError) as caught:
            jj.add_zone_folder(tmp_path, folder, "name", "zone/a", ["src"],
                               run=run, **kwargs)
        assert caught.value.answer == refusal
    assert calls == ([version, zone, zone] if waits else [version] if refused == "version" else [version, zone])
    assert sleeps == ([5] if waits else [])


@pytest.mark.parametrize("has_jj,sparse,listing,paths,added,record", [
    pytest.param(True, True, "src\n", ["src", "lib"], ("lib",), None, id="ccwuji-jj-entry-ignored"),
    pytest.param(False, True, "src/\n", ["src", "lib", "docs"], ("lib", "docs"), None, id="ccwuji-missing-in-order"),
    pytest.param(False, True, "src/\nlib\n", ["src", "lib"], (), None, id="ccwuji-nothing-missing"),
    pytest.param(False, False, "", ["src", "lib"], (), None, id="ccwuji-whole-tree"),
    pytest.param(False, True, "a\ntools\n", ["Cargo.lock", "a/x.txt", "tools/AGENTS.md", "a/y.txt", "b/w.txt"],
                 ("a/y.txt", "b/w.txt"), {"work_order_paths": ["Cargo.lock", "a/x.txt"],
                                          "needed_paths": ["tools/AGENTS.md"]}, id="recorded-cone"),
    pytest.param(False, True, "a\ntools\n", ["Cargo.lock", "a/x.txt", "tools/AGENTS.md", "a/y.txt", "b/w.txt"],
                 ("Cargo.lock", "a/x.txt", "tools/AGENTS.md", "a/y.txt", "b/w.txt"), {}, id="missing-record"),
])
def test_widen_folder(jj, tmp_path, monkeypatch, has_jj, sparse, listing, paths, added, record):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    if has_jj:
        (tmp_path / ".jj").mkdir()
    if record is not None:
        (tmp_path / "git-dir").mkdir()
        (tmp_path / ".git").write_text("gitdir: git-dir\n")
        (tmp_path / "Cargo.lock").write_text("lock\n")
        if record:
            (tmp_path / "git-dir/wuji-folder.json").write_text(json.dumps(record))
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        if argv[1:] == ["config", "--get", "core.sparseCheckout"]:
            return SimpleNamespace(returncode=0 if sparse else 1, stdout="true\n" if sparse else "", stderr="")
        output = listing if "list" in argv else "req/a/name\n" if "--show-current" in argv else (
            json.dumps({"verb": "need", "ok": True, "outcome": "added"}) if argv[0] == CCWUJI else "jj 0.47.1\n")
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    assert jj.widen_folder(tmp_path, paths, run=run) == added
    assert events == [([GIT, "branch", "--show-current"], str(tmp_path)),
                      ([GIT, "config", "--get", "core.sparseCheckout"], str(tmp_path)),
                      *([([GIT, "sparse-checkout", "list"], str(tmp_path))] if sparse else []),
                      *[([CCWUJI, "need", path, "--json"], str(tmp_path)) for path in added]]


@pytest.mark.parametrize("branch,waits", [
    pytest.param("zone/a", False, id="no-wait-zone"),
    pytest.param("req/a/name", False, id="no-wait-need"),
    pytest.param("req/a/name", True, id="default-waits-need"),
])
def test_widen_folder_wait(jj, tmp_path, monkeypatch, branch, waits):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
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
    monkeypatch.setattr(time, "sleep", sleeps.append)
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
        assert jj.widen_folder(tmp_path, ["src", "lib"],
                               run=run, **kwargs) == ("lib",)
    else:
        with pytest.raises(jj.JjError) as caught:
            jj.widen_folder(tmp_path, ["src", "lib"], run=run, **kwargs)
        assert caught.value.answer == refusal
    assert calls == ([command, command] if waits else [command])
    assert sleeps == ([5] if waits else [])


@pytest.mark.parametrize("found", [
    pytest.param(1, id="ccwuji-request"),
    pytest.param(2, id="ccwuji-two-zones"),
])
def test_remove_folder(jj, tmp_path, monkeypatch, found):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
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
        with pytest.raises(jj.JjError) as caught:
            jj.remove_folder(tmp_path, "name", run=run)
        assert str(folder) in str(caught.value) and str(tmp_path / "other") in str(caught.value)
        assert events == git
        return
    jj.remove_folder(tmp_path, "name", run=run)
    assert events == git + [([CCWUJI, "folder", "remove", str(folder), "--json", "--actor", "codeteam-land"],
                             str(tmp_path))]
