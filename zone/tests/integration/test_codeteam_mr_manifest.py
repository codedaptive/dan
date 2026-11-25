"""The history facade's manifest read and its repository setup under each history, from a written team manifest."""
import json
import os
import re
from types import SimpleNamespace

import pytest

from test_codeteam_jj import FakeRunner, load_jj, steps


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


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


@pytest.mark.parametrize("history,outcome,options,expected", [
    pytest.param("jj", None, {}, True, id="jj"),
    pytest.param(None, None, {}, True, id="history-absent"),
    pytest.param("mr", "written", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}}, True, id="mr-written"),
    pytest.param("mr", "already-done", {"integration": "integration", "zones": {"a": ["a"], "b": ["b", "c"]}}, False, id="mr-already-done"),
    pytest.param("mr", None, {"zones": {"a": ["a"]}}, None, id="mr-no-integration"),
    pytest.param("mr", None, {"integration": "integration"}, None, id="mr-no-zones"),
])
def test_setup_repo(tmp_path, monkeypatch, history, outcome, options, expected):
    jj = load_jj("mr_setup_test")
    manifest = tmp_path / "team.toml"
    manifest.write_text("[land]\n" + (f'history = "{history}"\n' if history else ""))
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
