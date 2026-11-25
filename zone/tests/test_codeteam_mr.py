"""The history facade's mr protocol: the mr runner and the mr version check."""
from types import SimpleNamespace

import pytest

from test_codeteam_jj import load_jj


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
