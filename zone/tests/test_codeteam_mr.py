"""The history facade's mr protocol: the mr runner and the mr version check, the manifest's history read, and
setup_repo under each history."""
import json
import re
from types import SimpleNamespace

import pytest

from test_codeteam_jj import FakeRunner, load_jj, steps


@pytest.mark.parametrize("actor,key,output,code,expected,error", [
    pytest.param("codeteam-land", None, '{"ok":true,"verb":"status","outcome":"ready"}', 0,
                 {"ok": True, "verb": "status", "outcome": "ready"}, None, id="default-actor"),
    pytest.param(None, "replay-1", '{"ok":true,"verb":"status","outcome":"ready"}', 0,
                 {"ok": True, "verb": "status", "outcome": "ready"}, None, id="key-no-actor"),
    pytest.param("builder", "replay-1", '{"ok":false,"verb":"status","outcome":"refused","lines":["blocked"]}', 1,
                 None, ("status", "refused", "blocked"), id="refusal"),
    pytest.param(None, None, 'not json', 2, None, ("2", "bad output"), id="non-json"),
    pytest.param(None, None, FileNotFoundError, None, None, ("mr not found",), id="no-mr"),
])
def test_codeteam_mr(tmp_path, actor, key, output, code, expected, error):
    jj = load_jj("mr_runner_test")
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        if output is FileNotFoundError:
            raise FileNotFoundError(argv[0])
        return SimpleNamespace(returncode=code, stdout=output, stderr="bad output")

    if error:
        with pytest.raises(jj.JjError) as caught:
            jj.codeteam_mr(["status"], tmp_path, config=tmp_path / "settings.toml", actor=actor, key=key, run=run)
        assert all(token in str(caught.value) for token in error)
    else:
        assert jj.codeteam_mr(["status"], tmp_path, config=tmp_path / "settings.toml", actor=actor, key=key, run=run) == expected
    expected_argv = [jj.MR, "status", "--json"]
    if actor is not None:
        expected_argv += ["--actor", actor]
    if key is not None:
        expected_argv += ["--key", key]
    assert len(calls) == 1
    assert calls[0][0] == expected_argv


@pytest.mark.parametrize("manifest,expected,error", [
    pytest.param(None, "jj", None, id="unset"), pytest.param("", "jj", None, id="empty"),
    pytest.param("[land]\n", "jj", None, id="absent"),
    pytest.param('[land]\nhistory = "jj"\n', "jj", None, id="jj"),
    pytest.param('[land]\nhistory = "mr"\n', "mr", None, id="mr"),
    pytest.param('[land]\nhistory = "git"\n', None, "'git'", id="unknown"),
    pytest.param('[land]\nhistory = ["mr"]\n', None, "['mr']", id="list-value"),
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
        assert jj.codeteam_jj_history(dict(jj.os.environ)) == expected
        monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
        assert jj.history() == "jj"


def test_history_home_manifest(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    manifest = tmp_path / "m" / "team.toml"
    manifest.parent.mkdir()
    manifest.write_text('[land]\nhistory = "mr"\n')
    jj = load_jj("history_home_test")
    try:
        result = jj.codeteam_jj_history({"CODETEAM_MANIFEST": "~/m/team.toml"})
    except jj.JjError as error:
        result = str(error)
    assert result == "mr"


@pytest.mark.parametrize("home,expected", [("absolute", "local"), ("relative", "mr")], ids=["home-absolute", "home-relative"])
def test_mr_home(tmp_path, monkeypatch, home, expected):
    monkeypatch.setenv("HOME", str(tmp_path) if home == "absolute" else "relative")
    jj = load_jj("mr_home_test")
    assert jj.MR == (str(tmp_path / ".local" / "bin" / "mr") if expected == "local" else "mr")


@pytest.mark.parametrize("output,expected", [
    pytest.param('{"verb":"version","ok":true,"version":"0.3.0"}', (0, 3, 0), id="minimum"),
    pytest.param('{"verb":"version","ok":true,"version":"0.2.9"}', None, id="old"),
    pytest.param('unreadable', None, id="unreadable"),
])
def test_mr_require_version(tmp_path, output, expected):
    jj = load_jj("mr_version_test")
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    if expected is None:
        with pytest.raises(jj.JjError):
            jj.mr_require_version(tmp_path, config=tmp_path / "settings.toml", run=run)
    else:
        assert jj.mr_require_version(tmp_path, config=tmp_path / "settings.toml", run=run) == expected
    assert calls == [[jj.MR, "--version", "--json"]]


@pytest.mark.parametrize("history,outcome,options,expected", [
    pytest.param("jj", None, {}, True, id="jj"),
    pytest.param("mr", "written", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}}, True, id="mr-written"),
    pytest.param("mr", "already-done", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}}, False, id="mr-already-done"),
    pytest.param("mr", None, {"zones": {"a": ["a"]}}, None, id="mr-no-integration"),
    pytest.param("mr", None, {"integration": "integration"}, None, id="mr-no-zones"),
])
def test_setup_repo(tmp_path, monkeypatch, history, outcome, options, expected):
    jj = load_jj("mr_setup_test")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    config = tmp_path / "settings.toml"
    config.write_text("[user]\nname = 'test'\n")
    monkeypatch.setenv("CODETEAM_EXPECTED_CONFIG", str(config))
    monkeypatch.setenv("CODETEAM_JJ_TEST_MARKER", "preserved")
    if history != "mr":
        fake = FakeRunner()
        assert jj.setup_repo(tmp_path, config=config, base="main", run=fake, **options) is True
        assert fake.events == steps(tmp_path, None, ("--version",), ("git", "init", "--colocate"),
                                    ("bookmark", "track", "main@origin"))
        return
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        response = ({"verb": "version", "ok": True, "version": "0.3.0"} if argv[1] == "--version"
                    else {"verb": "init", "ok": True, "outcome": outcome})
        return SimpleNamespace(returncode=0, stdout=json.dumps(response), stderr="")

    if expected is None:
        with pytest.raises(jj.JjError):
            jj.setup_repo(tmp_path, config=config, base="main", run=run, **options)
    else:
        assert jj.setup_repo(tmp_path, config=config, base="main", run=run, **options) is expected
        assert calls == [[jj.MR, "--version", "--json"],
                         [jj.MR, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
                          "--zone", "a=a", "--zone", "b=b,c", "--json", "--actor", "codeteam-land"]]
