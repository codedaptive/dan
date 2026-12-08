"""The history facade's ccwuji protocol: the runner and version check, the manifest's history read, setup_repo under
each history, and add_request_folder with `--with` partners."""
import json
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

# configured_environment is autouse: importing it writes the jj config and environment for every test here.
from test_codeteam_jj import FakeRunner, configured_environment, fake_lock, jj, load_jj, steps  # noqa: F401


@pytest.mark.parametrize("actor,key,output,code,expected,error", [
    pytest.param("default", None, '{"ok":true,"verb":"status","outcome":"ready"}', 0,
                 {"ok": True, "verb": "status", "outcome": "ready"}, None, id="default-actor"),
    pytest.param(None, "replay-1", '{"ok":true,"verb":"status","outcome":"ready"}', 0,
                 {"ok": True, "verb": "status", "outcome": "ready"}, None, id="key-no-actor"),
    pytest.param("builder", "replay-1", '{"ok":false,"verb":"status","outcome":"refused","lines":["blocked"],"exit":3}', 3,
                 None, "ccwuji status refused: blocked", id="refusal"),
    pytest.param(None, None, 'not json', 2, None, "ccwuji status exited 2: bad output", id="non-json"),
    pytest.param(None, None, FileNotFoundError, None, None, "ccwuji not found", id="no-ccwuji"),
])
def test_codeteam_ccwuji(tmp_path, actor, key, output, code, expected, error):
    jj = load_jj("ccwuji_runner_test")
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if output is FileNotFoundError:
            raise FileNotFoundError(argv[0])
        return SimpleNamespace(returncode=code, stdout=output, stderr="bad output")

    options = {"config": tmp_path / "settings.toml", "key": key, "run": run}
    if actor != "default":
        options["actor"] = actor
    if error:
        with pytest.raises(jj.JjError) as caught:
            jj.codeteam_ccwuji(["status"], tmp_path, **options)
        assert str(caught.value) == error
        # A refusal keeps ccwuji's whole answer, its "exit" field included (land reads answer["exit"]); else None.
        assert caught.value.answer == (json.loads(output) if code == 3 else None)
    else:
        assert jj.codeteam_ccwuji(["status"], tmp_path, **options) == expected
    expected_argv = [jj.CCWUJI, "status", "--json"]
    if actor is not None:
        expected_argv += ["--actor", "codeteam-land" if actor == "default" else actor]
    if key is not None:
        expected_argv += ["--key", key]
    assert len(calls) == 1
    assert calls[0][0] == expected_argv


@pytest.mark.parametrize("manifest,expected,error", [
    pytest.param(None, "jj", None, id="unset"), pytest.param("", "jj", None, id="empty"),
    pytest.param("[land]\n", "jj", None, id="absent"),
    pytest.param('[land]\nhistory = "jj"\n', "jj", None, id="jj"),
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
        if manifest == '[land]\nhistory = "mr"\n':
            try:
                actual = jj.history()
            except jj.JjError as caught:
                actual = str(caught)
            assert "'mr'" in actual
            assert '"jj"' in actual and '"ccwuji"' in actual
        else:
            with pytest.raises(jj.JjError, match=re.escape(error)):
                jj.history()
        with pytest.raises(jj.JjError, match=re.escape(error)):
            jj.codeteam_jj_history(dict(jj.os.environ))
    else:
        assert jj.history() == expected
        if expected == "ccwuji":
            assert jj.STATE_FOLDER == {"jj": ".jj", "ccwuji": ".git"}
        assert jj.codeteam_jj_history(dict(jj.os.environ)) == expected
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
        assert jj.history() == "jj"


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
    pytest.param('{"verb":"version","ok":true,"version":"0.9.0"}', (0, 9, 0), None, id="minimum"),
    pytest.param('{"verb":"version","ok":true,"version":"0.8.0"}', None, r"need 0\.9\.0 or later", id="old-0.8"),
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
            jj.ccwuji_require_version(tmp_path, config=tmp_path / "settings.toml", run=run)
    else:
        assert jj.ccwuji_require_version(tmp_path, config=tmp_path / "settings.toml", run=run) == expected
        assert jj.CCWUJI_MIN_VERSION == (0, 9, 0)
    assert calls == [[jj.CCWUJI, "--version", "--json"]]


@pytest.mark.parametrize("history,outcome,options,expected", [
    pytest.param("jj", None, {}, True, id="jj"),
    pytest.param("ccwuji", "written", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}}, True, id="ccwuji-written"),
    pytest.param("ccwuji", "written", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}, "runs_ccjin": False}, True, id="ccwuji-written-no-ccjin"),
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
    config = tmp_path / "settings.toml"
    config.write_text("[user]\nname = 'test'\n")
    monkeypatch.setenv("CODETEAM_EXPECTED_CONFIG", str(config))
    monkeypatch.setenv("CODETEAM_JJ_TEST_MARKER", "preserved")
    if history != "ccwuji":
        fake = FakeRunner()
        assert jj.setup_repo(tmp_path, config=config, base="main", run=fake, **options) is True
        assert fake.events == steps(tmp_path, None, ("--version",), ("git", "init", "--colocate"),
                                    ("bookmark", "track", "main@origin"))
        return
    calls = []
    exclude = tmp_path / "exclude"
    exclude.write_text("existing\n")

    def run(argv, **kwargs):
        calls.append(argv)
        if argv[0].endswith("/git") or argv[0] == "git":
            return SimpleNamespace(returncode=0, stdout=str(exclude) + "\n", stderr="")
        if argv[1] == "--version":
            response = {"verb": "version", "ok": True, "version": "0.9.0"}
        elif argv[1] == "guard":
            response = ({"verb": "guard install", "ok": False, "outcome": "refused", "lines": ["foreign pre-commit hook"], "exit": 3}
                        if outcome == "guard-refused" else {"verb": "guard install", "ok": True, "outcome": "written"})
        else:
            response = {"verb": "init", "ok": True, "outcome": "written" if outcome == "guard-refused" else outcome}
        return SimpleNamespace(returncode=3 if not response["ok"] else 0, stdout=json.dumps(response), stderr="")

    if expected is None:
        missing = "integration" if "integration" not in options else "zones"
        with pytest.raises(jj.JjError, match=re.escape(f"ccwuji init at {tmp_path} needs {missing}")):
            jj.setup_repo(tmp_path, config=config, base="main", run=run, **options)
    else:
        options.update(root_files=("README.md", "Makefile"), build_dirs=("build", "target"))
        if expected == "refused":
            with pytest.raises(jj.JjError) as caught:
                jj.setup_repo(tmp_path, config=config, base="main", run=run, **options)
            assert "pre-commit" in str(caught.value)
            assert caught.value.answer["outcome"] == "refused"
            assert exclude.read_text() == "existing\n"
        else:
            assert jj.setup_repo(tmp_path, config=config, base="main", run=run, **options) is expected
            assert exclude.read_text().splitlines() == ["existing", "/.test-record*"]
        expected_calls = [[jj.CCWUJI, "--version", "--json"],
                          [jj.CCWUJI, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
                           "--zone", "a=a", "--zone", "b=b,c", "--root-file", "README.md", "--root-file", "Makefile",
                           "--build-dir", "build", "--build-dir", "target", "--require-land", "approval",
                           "--require-publish", ("ccjin-proven|comments-only|g7-no-new-failure"
                                                 if options.get("runs_ccjin", True)
                                                 else "g7-passed|comments-only|g7-no-new-failure"),
                           "--require-hotfix", "hotfix-tested", "--json", "--actor", "codeteam-land"],
                          [jj.CCWUJI, "guard", "install", "--json", "--actor", "codeteam-land"]]
        assert calls[:3] == expected_calls
        if expected == "refused":
            assert len(calls) == 3
        else:
            assert len(calls) == 4
            assert calls[3][0].split("/")[-1] == "git"
            assert calls[3][1:] == ["rev-parse", "--git-path", "info/exclude"]


@pytest.mark.parametrize("history,zone", [
    pytest.param("ccwuji", ["zone/a", "zone/b", "c"], id="ccwuji-request-partners"),
])
def test_add_request_folder(jj, tmp_path, monkeypatch, history, zone):
    ccwuji = str(Path.home() / ".local/bin/ccwuji")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    (tmp_path / ".jj").mkdir()
    folder, zone_folder = tmp_path / "folder", tmp_path / "zone-folder"
    events = []

    def run(argv, **kw):
        events.append((list(argv), str(kw["cwd"])))
        output = '{"verb":"version","ok":true,"version":"0.9.0"}' if argv[0] == ccwuji and "--version" in argv else (
            '{"verb":"folder","ok":true,"outcome":"made"}' if argv[0] == ccwuji else "jj 0.47.1\n")
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    jj.add_request_folder(tmp_path, zone_folder, folder, "name", zone, ["src", "lib"],
                          config=tmp_path / "settings.toml", run=run, lock=fake_lock([]))
    assert events == [([ccwuji, "--version", "--json"], str(tmp_path)),
                      ([ccwuji, "folder", "request", "a", "name", str(folder), "--paths", "src", "lib",
                        "--with", "b", "--with", "c", "--json", "--actor", "codeteam-land"], str(tmp_path))]
