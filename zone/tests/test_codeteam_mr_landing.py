"""Landing backend contracts; literal legacy argv and Mortar cases share one comparison file."""

import contextlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import codeteam_jj as layer


@pytest.fixture
def mr_case(tmp_path, monkeypatch):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "mr"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / ".git").mkdir()
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "test"\n')
    calls = []
    answers = {}

    def run(argv, **kwargs):
        calls.append((list(argv), Path(kwargs["cwd"])))
        command = tuple(argv[1:])
        response = answers.get(command)
        if response is None:
            raise AssertionError(f"unexpected command: {argv}")
        code, output = response
        return SimpleNamespace(returncode=code, stdout=output, stderr="")

    return tmp_path, config, calls, answers, run


@pytest.mark.parametrize("code,answer,error,message", [
    pytest.param(0, {"verb": "squash", "ok": True, "outcome": "squashed", "lines": [], "change_id": "change",
                     "commit": "commit"}, None, "review a", id="squashed"),
    pytest.param(1, {"verb": "squash", "ok": False, "outcome": "refused", "lines": [], "change_id": "change",
                     "commit": "commit"}, "squash refused", "review a", id="refused"),
    pytest.param(0, {"verb": "squash", "ok": True, "outcome": "nothing-to-squash", "zone": "a", "source": "zone/a"},
                 "zone zone/a has nothing to squash", "review a", id="nothing-to-squash"),
    pytest.param(0, {"verb": "squash", "ok": True, "outcome": "squashed", "lines": [], "change_id": "change",
                     "commit": "commit"}, None, "-x review", id="dash-message"),
])
def test_squash(mr_case, code, answer, error, message):
    repo, config, calls, answers, run = mr_case
    args = ("squash", "a", f"--message={message}", "--json", "--actor", "codeteam-land")
    answers[args] = (code, json.dumps(answer))
    answers[("squash", "a", "--message", message, "--json", "--actor", "codeteam-land")] = (code, json.dumps(answer))
    if error is None:
        assert layer.squash(repo, repo / "zone", "main", "zone/a", message, config=config, run=run) == \
            layer.Squash("change", "commit", False)
    else:
        with pytest.raises(layer.JjError, match=error):
            layer.squash(repo, repo / "zone", "main", "zone/a", message, config=config, run=run)
    assert calls == [([str(Path.home() / ".local/bin/mr"), *args], repo)]


@pytest.mark.parametrize("outcome,ok,fields,status,conflicts", [
    pytest.param("joined", True, {}, "joined", {}, id="joined"),
    pytest.param("rebased", True, {"from": "old", "to": "new"}, "moved", {}, id="rebased"),
    pytest.param("conflicted", False, {"commit": "abc", "files": ["a/file"]},
                 "conflicted", {"abc": ("a/file",)}, id="conflicted"),
])
def test_join(mr_case, outcome, ok, fields, status, conflicts):
    repo, config, calls, answers, run = mr_case
    args = ("join", "--json")
    answers[args] = (0 if ok else 2, json.dumps({"verb": "join", "ok": ok, "outcome": outcome, "lines": [], **fields}))
    assert layer.join(repo, repo / "request", "@-", "zone/a", config=config, run=run) == layer.JoinResult(status, conflicts)
    assert calls == [([str(Path.home() / ".local/bin/mr"), *args], repo / "request")]


@pytest.mark.parametrize("outcome,ok,fields,expected", [
    pytest.param("landed", True, {"integration": "b" * 40}, (True, "b" * 40, (), ()), id="landed"),
    pytest.param("conflict", False, {"files": ["shared/f"]}, (False, None, ("shared/f",), ()), id="conflict"),
])
def test_land(mr_case, outcome, ok, fields, expected):
    repo, config, calls, answers, run = mr_case
    commit = "a" * 40
    verify = ("rev-parse", "--verify", commit + "^{commit}")
    trailer = ("log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly,separator=)", commit)
    answers[verify] = (0, commit + "\n")
    answers[trailer] = (0, "\n")
    args = ("land", commit, "--json", "--actor", "codeteam-land")
    answers[args] = (0 if ok else 2, json.dumps({"verb": "land", "ok": ok, "outcome": outcome, "lines": [],
                                                "commit": commit, **fields}))
    assert layer.land(repo, repo, "integration", commit, "land a", config=config, run=run) == layer.Landing(*expected)
    assert calls == [([layer.GIT, *verify], repo), ([layer.GIT, *trailer], repo),
                     ([str(Path.home() / ".local/bin/mr"), *args], repo)]


@pytest.mark.parametrize("moved,lands", [(False, True), (True, True), (False, False)],
                         ids=["publish", "base-moved", "base-unmoved-after-publish"])
def test_publish(mr_case, moved, lands):
    repo, config, calls, answers, run = mr_case
    answers[("rev-parse", "main")] = (0, "other\n" if moved else "old\n")
    answers[("rev-parse", "integration")] = (0, "new\n")
    args = ("publish", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "publish", "ok": True, "outcome": "published", "lines": []}))
    if moved:
        with pytest.raises(layer.PublishRefused):
            layer.publish(repo, "main", "integration", "old", config=config, run=run)
        assert all(argv[0] != str(Path.home() / ".local/bin/mr") for argv, _ in calls)
    elif not lands:
        # mr answers ok, yet the base still reads the old commit afterwards: the read-back refuses.
        with pytest.raises(layer.PublishRefused):
            layer.publish(repo, "main", "integration", "old", config=config, run=run)
        assert ([str(Path.home() / ".local/bin/mr"), *args], repo) in calls
    else:
        # Read-back must see the moved base after the publish.
        original = run
        def run_with_move(argv, **kwargs):
            result = original(argv, **kwargs)
            if tuple(argv[1:]) == args:
                answers[("rev-parse", "main")] = (0, "new\n")
            return result
        assert layer.publish(repo, "main", "integration", "old", config=config, run=run_with_move) == "new"
        assert ([str(Path.home() / ".local/bin/mr"), *args], repo) in calls
        assert all("jj" not in Path(argv[0]).name for argv, _ in calls)


@pytest.mark.parametrize("scenario", ["missing-published", "published-locked", "other-locked", "folder-refused", "argv"])
def test_move_zones(mr_case, scenario):
    repo, config, calls, answers, run = mr_case
    folders = {"zone/a": repo / "a", "zone/b": repo / "b"}
    locked = {"published-locked": "zone%2Fa", "other-locked": "zone%2Fb"}.get(scenario)
    def try_lock(path):
        return contextlib.nullcontext(locked is None or locked not in str(path))

    if scenario == "missing-published":
        with pytest.raises(ValueError):
            layer.move_zones(repo, "main", folders, config=config, run=run, try_lock=try_lock)
        assert calls == []
        return

    moves = [] if scenario == "other-locked" else ["--move", "b"]
    args = ("after-publish", "a", *moves, "--json", "--actor", "codeteam-land")
    refused = scenario == "folder-refused"
    answers[args] = (1 if refused else 0, json.dumps({
        "verb": "after-publish", "ok": not refused, "outcome": "refused" if refused else "moved",
        "lines": [], "moved": ["a"] if refused or not moves else ["a", "b"], "current": [],
        "conflicted": [], "rebase": [], "folders_moved": [],
        "folders_refused": [str(folders["zone/b"])] if refused else [], "folders_failed": [],
    }))
    def run_with_absent_refs(argv, **kwargs):
        if argv[0] == layer.GIT:
            calls.append((list(argv), Path(kwargs["cwd"])))
            return SimpleNamespace(returncode=1, stdout="", stderr="")
        return run(argv, **kwargs)

    result = layer.move_zones(repo, "main", folders, config=config, run=run_with_absent_refs,
                              try_lock=try_lock, published="zone/a")
    if scenario == "published-locked":
        assert [result[key].status for key in folders] == ["later", "later"]
        assert calls == []
        return
    assert result["zone/a"].status == "moved"
    assert result["zone/b"].status == {"other-locked": "later", "folder-refused": "failed"}.get(scenario, "moved")
    if refused:
        assert result["zone/b"].error
    mr_calls = [(argv, cwd) for argv, cwd in calls if argv[0] == layer.MR]
    assert mr_calls == [([layer.MR, *args], repo)]


@pytest.mark.parametrize("origin", ["base", "other"], ids=["back-out", "origin-mismatch"])
def test_reset_integration(mr_case, origin):
    repo, config, calls, answers, run = mr_case
    args = ("back-out", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "back-out", "ok": True, "outcome": "backed-out",
                                    "lines": [], "integration": "base"}))
    answers[("rev-parse", "main")] = (0, origin + "\n")
    if origin == "base":
        assert layer.reset_integration(repo, "integration", "main", config=config, run=run) == "base"
    else:
        with pytest.raises(layer.JjError):
            layer.reset_integration(repo, "integration", "main", config=config, run=run)
    assert ([str(Path.home() / ".local/bin/mr"), *args], repo) in calls
    assert all("jj" not in Path(argv[0]).name for argv, _ in calls)


@pytest.mark.parametrize("exists", [True, False], ids=["withdrawn", "missing-squash"])
def test_withdraw(mr_case, exists):
    repo, config, calls, answers, run = mr_case
    answers[("rev-parse", "refs/mortar/squash/a")] = (0, "commit\n") if exists else (1, "")
    args = ("withdraw", "a", "--json", "--actor", "codeteam-land")
    answers[args] = (0, json.dumps({"verb": "withdraw", "ok": True, "outcome": "withdrawn",
                                    "lines": [], "change_id": "change", "withdrawn": "commit"}))
    kept = []
    def keep(commit):
        kept.append((commit, list(calls)))
    if exists:
        assert layer.withdraw(repo, repo / "zone", "main", "zone/a", config=config, run=run, keep=keep) == \
            layer.Squash("change", "commit", False)
        assert kept and kept[0][0] == "commit"
        assert all("withdraw" not in argv for argv, _ in kept[0][1])
        assert ([str(Path.home() / ".local/bin/mr"), *args], repo) in calls
    else:
        with pytest.raises(layer.JjError):
            layer.withdraw(repo, repo / "zone", "main", "zone/a", config=config, run=run, keep=keep)
        assert not kept
        assert all("withdraw" not in argv for argv, _ in calls)


@pytest.fixture
def jj_case(tmp_path, monkeypatch, history):
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\n' + (f'history = "{history}"\n' if history != "absent" else ''))
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / ".jj").mkdir()
    (tmp_path / ".git").mkdir()
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "test"\n')
    calls, answers = [], {("--version",): ("jj 0.47.1\n", "")}

    def run(argv, **kwargs):
        assert argv[:3] == ["/opt/homebrew/bin/jj", "--config", 'ui.editor="false"']
        command = tuple(argv[3:])
        calls.append((command, Path(kwargs["cwd"])))
        answer = answers.get(command, ("", ""))
        stdout, stderr = answer.pop(0) if isinstance(answer, list) else answer
        return SimpleNamespace(returncode=0, stdout=stdout, stderr=stderr)

    return tmp_path, config, calls, answers, run


@pytest.mark.parametrize("history", ["jj", "absent"])
def test_squash_jj(jj_case):
    repo, config, calls, answers, run = jj_case
    folder = repo / "zone"
    answers[("log", "--no-graph", "-r", "origin..team/zone-a", "-T", 'commit_id ++ "\\n"')] = ("c0ffee\n", "")
    answers[("new", "origin", "--no-edit", "-m", "squash")] = ("", "Created new commit wuoxstor 9c557ab6 (empty) squash\n")
    answers[("log", "--no-graph", "-r", "wuoxstor", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"')] = ("wuoxstorqmysrksmzztlsyskztssszqq 9c557ab6 clean\n", "")
    assert layer.squash(repo, folder, "origin", "team/zone-a", "squash", config=config, run=run) == \
        layer.Squash("wuoxstorqmysrksmzztlsyskztssszqq", "9c557ab6", False)
    assert calls == [(command, folder) for command in [
        ("--version",),
        ("log", "--no-graph", "-r", "origin..team/zone-a", "-T", 'commit_id ++ "\\n"'),
        ("log", "--no-graph", "-r", "roots(origin..team/zone-a):: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        ("new", "origin", "--no-edit", "-m", "squash"),
        ("squash", "--from", "origin..team/zone-a", "--into", "wuoxstor", "-u"),
        ("log", "--no-graph", "-r", "wuoxstor", "-T", 'change_id ++ " " ++ commit_id ++ " " ++ if(conflict, "conflicted", "clean") ++ "\\n"'),
        ("bookmark", "set", "team/zone-a", "-r", "wuoxstor"), ("new", "wuoxstor")]]


@pytest.mark.parametrize("history,source", [("jj", None), ("absent", None), ("jj", "abc123")],
                         ids=["jj", "absent", "jj-source"])
def test_join_jj(jj_case, history, source):
    repo, config, calls, _, run = jj_case
    folder = repo / "request"
    kwargs = {"source": source} if source else {}
    assert layer.join(repo, folder, "@-", "zone-a", config=config, run=run, **kwargs) == \
        layer.JoinResult("moved" if kwargs else "joined", {})
    middle = [("rebase", "-s", "abc123", "-o", "zone-a")] if kwargs else [
        ("log", "--no-graph", "-r", "@-..zone-a", "-T", 'commit_id ++ "\\n"')]
    commands = [("--version",), *middle,
        ("log", "--no-graph", "-r", "zone-a..@-", "-T", 'if(conflict, commit_id ++ "\\n")')]
    if not kwargs:
        commands.append(("bookmark", "move", "zone-a", "--to", "@-"))
    assert calls == [(command, folder) for command in commands]


@pytest.mark.parametrize("history", ["jj", "absent"])
def test_land_jj(jj_case):
    repo, config, calls, answers, run = jj_case
    folder = repo / "integration"
    answers[("new", "integration", "squash", "--no-edit", "-m", "land b")] = ("", "Created new commit vzmymmuw a08b4c79 land b\n")
    answers[("log", "--no-graph", "-r", "vzmymmuw", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"')] = ("clean\n", "")
    answers[("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"')] = ("a08b4c79\n", "")
    assert layer.land(repo, folder, "integration", "squash", "land b", config=config, run=run) == \
        layer.Landing(True, "a08b4c79", (), ())
    assert calls == [(command, folder) for command in [("--version",),
        ("new", "integration", "squash", "--no-edit", "-m", "land b"),
        ("log", "--no-graph", "-r", "vzmymmuw", "-T", 'if(conflict, "conflicted", "clean") ++ "\\n"'),
        ("bookmark", "move", "integration", "--to", "vzmymmuw"), ("new", "integration"),
        ("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"')]]


@pytest.mark.parametrize("history", ["jj", "absent"])
def test_publish_jj(jj_case):
    repo, config, calls, answers, run = jj_case
    target = ("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"')
    base = ("log", "--no-graph", "-r", "main", "-T", 'commit_id ++ "\\n"')
    answers[target] = ("1c68311e\n", "")
    answers[base] = [("d5a68e22\n", ""), ("other\n", "")]
    with pytest.raises(layer.PublishRefused):
        layer.publish(repo, "main", "integration", "d5a68e22", config=config, run=run)
    assert calls == [(command, repo) for command in [("--version",), target, base,
        ("bookmark", "move", "main", "--from", "d5a68e22", "--to", "1c68311e"), base]]


@pytest.mark.parametrize("history", ["jj", "absent"])
def test_reset_integration_jj(jj_case):
    repo, config, calls, answers, run = jj_case
    answers[("log", "--no-graph", "-r", "integration & merges() ~ ::main", "-T", 'change_id ++ "\\n"')] = ("stale\n", "")
    answers[("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"')] = ("base\n", "")
    assert layer.reset_integration(repo, "integration", "main", config=config, run=run) == "base"
    assert calls == [(command, repo) for command in [("--version",),
        ("log", "--no-graph", "-r", "integration & merges() ~ ::main", "-T", 'change_id ++ "\\n"'),
        ("bookmark", "set", "integration", "-r", "main", "--allow-backwards"), ("new", "integration"),
        ("abandon", "stale"), ("log", "--no-graph", "-r", "integration", "-T", 'commit_id ++ "\\n"')]]


@pytest.mark.parametrize("history", ["jj", "absent"])
def test_withdraw_jj(jj_case):
    repo, config, calls, answers, run = jj_case
    folder = repo / "zone"
    record = repo / ".jj" / "codeteam-squash-zone%2Fa"
    record.write_text("nxrrlxty\n")
    place = ("log", "--no-graph", "-r", "change_id(nxrrlxty)", "-T", 'commit_id ++ " " ++ if(self.contained_in("::main"), "published", if(self.contained_in("main::"), "current", "behind")) ++ "\\n"')
    answers[place] = ("c0ffee current\n", "")
    kept = []
    assert layer.withdraw(repo, folder, "main", "zone/a", config=config, run=run,
                          keep=lambda commit: kept.append((commit, list(calls)))) == layer.Squash("nxrrlxty", "c0ffee", False)
    assert kept[0][0] == "c0ffee"
    assert kept[0][1] == calls[:3]
    assert calls == [(command, folder) for command in [("--version",), place,
        ("log", "--no-graph", "-r", "nxrrlxty:: & working_copies() ~ @", "-T", 'working_copies.map(|w| w.name()).join("\\n") ++ "\\n"'),
        ("log", "--no-graph", "-r", "nxrrlxty..zone/a", "-T", 'commit_id ++ "\\n"'),
        ("bookmark", "set", "zone/a", "-r", "main", "--allow-backwards"), ("abandon", "nxrrlxty"),
        ("new", "zone/a"), ("log", "--no-graph", "-r", "main..zone/a", "-T", 'if(conflict, commit_id ++ "\\n")')]]
    assert not record.exists()
