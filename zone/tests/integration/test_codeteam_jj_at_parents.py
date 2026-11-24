import subprocess

import pytest

from codeteam_jj_at_parents import jj_at_parents


@pytest.mark.parametrize("case, expected", [
    pytest.param("two-parents", ["own", "partner"], id="two-parents-in-order"),
    pytest.param("nonzero", None, id="nonzero-exit"),
    pytest.param("timeout", None, id="timeout"),
    pytest.param("no-config", None, id="no-config"),
])
def test_jj_at_parents(tmp_path, case, expected):
    config = tmp_path / "jj-config.toml"
    config.write_text("")
    environ = {} if case == "no-config" else {"JJ_CONFIG": str(config)}
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        if case == "timeout":
            raise subprocess.TimeoutExpired(argv, 1)
        return subprocess.CompletedProcess(argv, 1 if case == "nonzero" else 0, "own\npartner\n", "error")

    assert jj_at_parents(tmp_path, environ, run=run) == expected
    if case == "two-parents":
        assert len(calls) == 1
        assert "--ignore-working-copy" in calls[0]
        assert calls[0][calls[0].index("-r") + 1] == "@"
    if case == "no-config":
        assert calls == []
