"""The history facade's ccwuji protocol: the runner and version check, the manifest's history read, setup_repo, and
add_request_folder with `--with` partners."""
import json
import os
import re
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

# configured_environment is autouse: importing it sets the caller's environment marker for every test here.
from test_codeteam_jj import configured_environment, fake_lock, jj, load_jj  # noqa: F401


REFUSAL = '{"ok":false,"verb":"status","outcome":"refused","lines":["blocked"],"exit":3}'


@pytest.mark.parametrize("actor,key,output,code,stderr,expected,error,wait", [
    pytest.param("default", None, '{"ok":true,"verb":"status","outcome":"ready"}', 0, "",
                 {"ok": True, "verb": "status", "outcome": "ready"}, None, None, id="default-actor"),
    pytest.param(None, "replay-1", '{"ok":true,"verb":"status","outcome":"ready"}', 0, "",
                 {"ok": True, "verb": "status", "outcome": "ready"}, None, None, id="key-no-actor"),
    pytest.param("builder", "replay-1", REFUSAL, 3, "  \n",
                 {"ok": False, "verb": "status", "outcome": "refused", "lines": ["blocked"], "exit": 3},
                 "ccwuji status refused: blocked", None, id="refusal-blank-stderr"),
    pytest.param("builder", "replay-1", REFUSAL, 3, " zone moved \n",
                 {"ok": False, "verb": "status", "outcome": "refused", "lines": ["blocked"], "exit": 3,
                  "stderr": "zone moved"},
                 "ccwuji status refused: blocked; stderr: zone moved", None, id="refusal-stderr"),
    pytest.param(None, None, 'not json', 2, "bad output", None, "ccwuji status exited 2: bad output", None,
                 id="non-json"),
    pytest.param(None, None, FileNotFoundError, None, "", None, "ccwuji not found", None, id="no-ccwuji"),
    pytest.param("default", None, '{"ok":true,"verb":"status","outcome":"ready"}', 0, "",
                 {"ok": True, "verb": "status", "outcome": "ready"}, None, False, id="environment-no-wait"),
    pytest.param("default", None, '{"ok":true,"verb":"status","outcome":"ready"}', 0, "",
                 {"ok": True, "verb": "status", "outcome": "ready"}, None, True, id="environment-wait"),
])
def test_codeteam_ccwuji(tmp_path, monkeypatch, actor, key, output, code, stderr, expected, error, wait):
    if wait is not None:
        monkeypatch.setenv("WUJI_FOLDERS_WAIT_SECS", "17")
    jj = load_jj("ccwuji_runner_test")
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if output is FileNotFoundError:
            raise FileNotFoundError(argv[0])
        return SimpleNamespace(returncode=code, stdout=output, stderr=stderr)

    options = {"key": key, "run": run}
    if wait is not None:
        options["wait"] = wait
    if actor != "default":
        options["actor"] = actor
    if error:
        with pytest.raises(jj.JjError) as caught:
            jj.codeteam_ccwuji(["status"], tmp_path, **options)
        assert str(caught.value) == error
        assert caught.value.answer == expected
    else:
        assert jj.codeteam_ccwuji(["status"], tmp_path, **options) == expected
    expected_argv = [jj.CCWUJI, "status", "--json"]
    if actor is not None:
        expected_argv += ["--actor", "codeteam-land" if actor == "default" else actor]
    if key is not None:
        expected_argv += ["--key", key]
    assert len(calls) == 1
    assert calls[0][0] == expected_argv
    if wait is False:
        assert "env" in calls[0][1]
        assert calls[0][1]["env"]["WUJI_FOLDERS_WAIT_SECS"] == "0"
        assert calls[0][1]["env"]["CODETEAM_JJ_TEST_MARKER"] == "preserved"
        assert calls[0][1]["env"] == {**os.environ, "WUJI_FOLDERS_WAIT_SECS": "0"}
    elif wait is True:
        assert "env" not in calls[0][1]


@pytest.mark.parametrize("scenario,expected_calls,expected_sleeps", [
    ("oplog-then-ok", 3, [5, 5]),
    ("join-lock-then-ok", 3, [5, 5]),
    ("folders-lock-many-then-ok", 8, [5] * 7),
    ("other-refusal-not-retried", 1, []),
    ("busy-no-lock-not-retried", 1, []),
    ("lock-no-wait", 1, []),
])
def test_codeteam_ccwuji_wait(tmp_path, monkeypatch, capsys, scenario, expected_calls, expected_sleeps):
    jj = load_jj("ccwuji_wait_test")
    refusal = {"verb": "status", "ok": False, "outcome": "failed", "exit": 5,
               "next": "repeat the same command", "lines": [
                   f"the op log's lock: {tmp_path}/.git/wuji/locks/oplog.lock is held by pid 123 on host h for op K since 123 (unix seconds); wait for it to finish"],
               "owner": None}
    if scenario in ("join-lock-then-ok", "folders-lock-many-then-ok", "lock-no-wait"):
        lock = "folders.lock" if scenario == "folders-lock-many-then-ok" else "join-z.lock"
        refusal = {"verb": "status", "ok": False, "outcome": "busy", "exit": 4,
                   "next": "repeat the same command later", "lines": [
                       f"the lock {tmp_path}/.git/wuji/locks/{lock} is held by pid 78284 on bob-mbpm for op held-by-test since 1796817662 (unix seconds); nothing ran"],
                   "owner": "pid 78284 on bob-mbpm", "holder_pid": 78284, "holder_host": "bob-mbpm",
                   "holder_key": "held-by-test", "since": 1796817662}
    elif scenario == "other-refusal-not-retried":
        refusal = {"verb": "status", "ok": False, "outcome": "refused", "exit": 3, "lines": ["blocked"]}
    elif scenario == "busy-no-lock-not-retried":
        refusal = {"verb": "status", "ok": False, "outcome": "busy", "exit": 4, "lines": [
            "the ref refs/heads/zone/z moved since it was read at abc123; nothing ran"]}
    ok = {"verb": "status", "ok": True, "outcome": "ready"}
    calls, sleeps = [], []
    monkeypatch.setattr(time, "sleep", sleeps.append)
    succeeds = scenario in ("oplog-then-ok", "join-lock-then-ok", "folders-lock-many-then-ok")

    def run(argv, **kwargs):
        calls.append(list(argv))
        answer = ok if succeeds and len(calls) >= expected_calls else refusal
        return SimpleNamespace(returncode=0 if answer["ok"] else answer["exit"], stdout=json.dumps(answer), stderr="")

    options = {"run": run}
    if scenario == "lock-no-wait":
        options["wait"] = False
    if succeeds:
        try:
            result = jj.codeteam_ccwuji(["status"], tmp_path, **options)
        except jj.JjError as error:
            result = error.answer
        assert result == ok
    else:
        with pytest.raises(jj.JjError) as caught:
            jj.codeteam_ccwuji(["status"], tmp_path, **options)
        assert caught.value.answer == refusal
    assert calls == [[jj.CCWUJI, "status", "--json", "--actor", "codeteam-land"]] * expected_calls
    assert sleeps == expected_sleeps
    stderr = capsys.readouterr().err
    if succeeds:
        assert stderr.count(refusal["lines"][0]) == 1
        assert len(stderr.splitlines()) == 1
    else:
        assert stderr == ""


@pytest.mark.parametrize("manifest,expected,error", [
    pytest.param(None, "ccwuji", None, id="unset"), pytest.param("", "ccwuji", None, id="empty"),
    pytest.param("[land]\n", "ccwuji", None, id="absent"),
    pytest.param('[land]\nhistory = "jj"\n', None, "'jj'", id="jj"),
    pytest.param('[land]\nhistory = "ccwuji"\n', "ccwuji", None, id="ccwuji"),
    pytest.param('[land]\nhistory = "mr"\n', None, "'mr'", id="mr-refused"),
    pytest.param('[land]\nhistory = "git"\n', None, "'git'", id="unknown"),
    pytest.param('[land]\nhistory = ["ccwuji"]\n', None, "['ccwuji']", id="list-value"),
    pytest.param('land = "x"\n', None, "'x'", id="land-not-table"),
    pytest.param("unreadable", None, "cannot read the manifest CODETEAM_MANIFEST={path}", id="unreadable"),
    pytest.param(b"\xff\xfe[land]", None, "cannot read the manifest CODETEAM_MANIFEST={path}", id="not-utf8"),
])
def test_history(tmp_path, monkeypatch, manifest, expected, error):
    jj = load_jj("history_test")
    path = tmp_path / "team.toml"
    if manifest is None:
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    elif not manifest:
        monkeypatch.setenv("CODETEAM_MANIFEST", "")
    else:
        if isinstance(manifest, bytes):
            path.write_bytes(manifest)
        elif manifest != "unreadable":
            path.write_text(manifest)
        monkeypatch.setenv("CODETEAM_MANIFEST", str(path))
    if error:
        error = error.replace("{path}", str(path))
        with pytest.raises(jj.JjError, match=re.escape(error)):
            jj.history()
        with pytest.raises(jj.JjError, match=re.escape(error)):
            jj.codeteam_jj_history(dict(jj.os.environ))
    else:
        assert jj.history() == expected
        if expected == "ccwuji":
            assert jj.STATE_FOLDER == {"ccwuji": ".git"}
        assert jj.codeteam_jj_history(dict(jj.os.environ)) == expected
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
        assert jj.history() == "ccwuji"


def test_history_home_manifest(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    manifest = tmp_path / "m" / "team.toml"
    manifest.parent.mkdir()
    manifest.write_text('[land]\nhistory = "ccwuji"\n')
    jj = load_jj("history_home_test")
    try:
        result = jj.codeteam_jj_history({"CODETEAM_MANIFEST": "~/m/team.toml"})
    except jj.JjError as error:
        result = str(error)
    assert result == "ccwuji"


@pytest.mark.parametrize("home,expected", [("absolute", "local"), ("relative", "ccwuji")], ids=["home-absolute", "home-relative"])
def test_ccwuji_home(tmp_path, monkeypatch, home, expected):
    monkeypatch.setenv("HOME", str(tmp_path) if home == "absolute" else "relative")
    jj = load_jj("ccwuji_home_test")
    assert jj.CCWUJI == (str(tmp_path / ".local" / "bin" / "ccwuji") if expected == "local" else "ccwuji")


@pytest.mark.parametrize("output,expected,error", [
    pytest.param('{"verb":"version","ok":true,"version":"0.9.4"}', (0, 9, 4), None, id="minimum"),
    pytest.param('{"verb":"version","ok":true,"version":"0.9.3"}', None, r"need 0\.9\.4 or later", id="old-0.9.3"),
    pytest.param('{"verb":"version","ok":true,"version":"0.9.2"}', None, r"need 0\.9\.4 or later", id="old-0.9.2"),
    pytest.param('{"verb":"version","ok":true,"version":"0.8.0"}', None, r"need 0\.9\.4 or later", id="old-0.8"),
    pytest.param('unreadable', None, "ccwuji", id="unreadable"),
])
def test_ccwuji_require_version(tmp_path, output, expected, error):
    jj = load_jj("ccwuji_version_test")
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    if expected is None:
        with pytest.raises(jj.JjError, match=error):
            jj.ccwuji_require_version(tmp_path, run=run)
    else:
        assert jj.ccwuji_require_version(tmp_path, run=run) == expected
        assert jj.CCWUJI_MIN_VERSION == (0, 9, 4)
    assert calls == [[jj.CCWUJI, "--version", "--json"]]


@pytest.mark.parametrize("history,outcome,options,expected", [
    pytest.param("ccwuji", "written", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}}, True, id="ccwuji-written"),
    pytest.param("ccwuji", "written", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}, "guard_chain": ".githooks"}, True, id="chain-set"),
    pytest.param("ccwuji", "written", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}, "runs_ccjin": False}, True, id="ccwuji-written-no-ccjin"),
    pytest.param("ccwuji", "written", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}, "runs_ccjin": True}, True, id="ccwuji-written-ccjin"),
    pytest.param("ccwuji", "already-done", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}}, False, id="ccwuji-already-done"),
    pytest.param("ccwuji", "guard-refused", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}}, "refused", id="ccwuji-foreign-hook"),
    pytest.param("ccwuji", None, {"zones": {"a": ["a"]}}, None, id="ccwuji-no-integration"),
    pytest.param("ccwuji", None, {"integration": "integration"}, None, id="ccwuji-no-zones"),
])
def test_setup_repo(tmp_path, monkeypatch, history, outcome, options, expected):
    jj = load_jj("ccwuji_setup_test")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setenv("CODETEAM_JJ_TEST_MARKER", "preserved")
    calls = []
    exclude = tmp_path / "exclude"
    exclude.write_text("existing\n")
    chain = options.pop("guard_chain", None)

    def run(argv, **kwargs):
        calls.append(argv)
        if argv[0].endswith("/git") or argv[0] == "git":
            if argv[1:] == ["config", "--get", "codeteam.guardChain"]:
                return SimpleNamespace(returncode=0 if chain else 1, stdout=chain or "", stderr="")
            return SimpleNamespace(returncode=0, stdout=str(exclude) + "\n", stderr="")
        if argv[1] == "--version":
            response = {"verb": "version", "ok": True, "version": "0.9.4"}
        elif argv[1] == "guard":
            response = ({"verb": "guard install", "ok": False, "outcome": "refused", "lines": ["foreign pre-commit hook"], "exit": 3}
                        if outcome == "guard-refused" else {"verb": "guard install", "ok": True, "outcome": "written"})
        else:
            response = {"verb": "init", "ok": True, "outcome": "written" if outcome == "guard-refused" else outcome}
        return SimpleNamespace(returncode=3 if not response["ok"] else 0, stdout=json.dumps(response), stderr="")

    if expected is None:
        missing = "integration" if "integration" not in options else "zones"
        with pytest.raises(jj.JjError, match=re.escape(f"ccwuji init at {tmp_path} needs {missing}")):
            jj.setup_repo(tmp_path, base="main", run=run, **options)
    else:
        options.update(root_files=("README.md", "Makefile"), build_dirs=("build", "target"))
        if expected == "refused":
            with pytest.raises(jj.JjError) as caught:
                jj.setup_repo(tmp_path, base="main", run=run, **options)
            assert "pre-commit" in str(caught.value)
            assert caught.value.answer["outcome"] == "refused"
            assert exclude.read_text() == "existing\n"
        else:
            assert jj.setup_repo(tmp_path, base="main", run=run, **options) is expected
            assert exclude.read_text().splitlines() == ["existing", "/.test-record*"]
        expected_calls = [[jj.CCWUJI, "--version", "--json"],
                          [jj.CCWUJI, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
                           "--zone", "a=a", "--zone", "b=b,c", "--root-file", "README.md", "--root-file", "Makefile",
                           "--build-dir", "build", "--build-dir", "target", "--require-land", "approval",
                           "--require-publish", "ccjin-proven|g7-passed|comments-only|g7-no-new-failure",
                           "--require-hotfix", "hotfix-tested", "--json", "--actor", "codeteam-land"],
                          [jj.GIT, "config", "--get", "codeteam.guardChain"],
                          [jj.CCWUJI, "guard", "install", *(["--chain", chain] if chain else []),
                           "--json", "--actor", "codeteam-land"]]
        assert calls[:4] == expected_calls
        if expected == "refused":
            assert len(calls) == 4
        else:
            assert len(calls) == 5
            assert calls[4] == [jj.GIT, "rev-parse", "--git-path", "info/exclude"]


@pytest.mark.parametrize("history,zone", [
    pytest.param("ccwuji", ["zone/a", "zone/b", "c"], id="ccwuji-request-partners"),
])
def test_add_request_folder(jj, tmp_path, monkeypatch, history, zone):
    ccwuji = str(Path.home() / ".local/bin/ccwuji")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    folder, zone_folder = tmp_path / "folder", tmp_path / "zone-folder"
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        output = ('{"verb":"version","ok":true,"version":"0.9.4"}' if "--version" in argv
                  else '{"verb":"folder","ok":true,"outcome":"made"}')
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    jj.add_request_folder(tmp_path, zone_folder, folder, "name", zone, ["src", "lib"],
                          run=run, lock=fake_lock([]))
    assert events == [([ccwuji, "--version", "--json"], str(tmp_path)),
                      ([ccwuji, "folder", "request", "a", "name", str(folder), "--paths", "src", "lib",
                        "--with", "b", "--with", "c", "--json", "--actor", "codeteam-land"], str(tmp_path))]
