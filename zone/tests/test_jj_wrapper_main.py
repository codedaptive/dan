import pytest

from jj_wrapper_main import jj_wrapper_main


@pytest.mark.parametrize("history,args,tokens", [
    pytest.param("ccwuji", ["commit"], ("ccwuji save",), id="commit"),
    pytest.param("ccwuji", ["-R", "commit", "resolve"], ("ccwuji resolve",), id="resolve-after-repository"),
    pytest.param("ccwuji", ["--repository", "commit", "status"], ("ccwuji status", "git diff", "git log"), id="status"),
    pytest.param("ccwuji", ["--config", "commit", "diff"], ("ccwuji status", "git diff", "git log"), id="diff"),
    pytest.param("ccwuji", ["--config-file", "commit", "log"], ("ccwuji status", "git diff", "git log"), id="log"),
    pytest.param("ccwuji", ["--at-op", "commit", "show"], ("ccwuji status", "git diff", "git log"), id="show"),
    pytest.param("ccwuji", ["--at-operation", "commit", "new"], ("ccwuji save", "ccwuji resolve", "ccwuji status", "git diff", "git log"), id="other"),
    pytest.param("ccwuji", ["--color", "commit"], ("ccwuji save", "ccwuji resolve", "ccwuji status", "git diff", "git log"), id="no-verb"),
    pytest.param("jj", ["commit"], (), id="jj-team"),
    pytest.param("absent", ["commit"], (), id="history-absent"),
    pytest.param("unreadable", ["commit"], (), id="history-unreadable"),
])
def test_jj_wrapper_main(tmp_path, capsys, history, args, tokens):
    manifest = tmp_path / "team.toml"
    if history != "unreadable":
        manifest.write_text("[land]\n" + (f'history = "{history}"\n' if history != "absent" else ""))
    config = tmp_path / "jj.toml"
    config.write_text("")
    environ = {"CODETEAM_MANIFEST": str(manifest), "JJ_CONFIG": str(config)}
    calls = []
    result = jj_wrapper_main(args, environ, me=str(tmp_path / "wrapper"), jj="/real/jj",
                             execve=lambda *args: calls.append(args))
    err = capsys.readouterr().err
    if tokens:
        assert result == 2
        assert calls == []
        assert err.count("\n") == 1
        assert all(token in err for token in tokens)
        assert all(token not in err for token in
                   ("ccwuji save", "ccwuji resolve", "ccwuji status", "git diff", "git log") if token not in tokens)
    else:
        assert result == 0
        assert len(calls) == 1
        assert calls[0][:2] == ("/real/jj", ["/real/jj", *args])
        assert err == ""


def test_missing_config_is_refused_with_wrapper_diagnostic(tmp_path, capsys):
    calls = []
    result = jj_wrapper_main(["status"], {}, me=str(tmp_path / "wrapper"),
                                     jj="/real/jj", execve=lambda *args: calls.append(args))
    assert result == 2
    assert calls == []
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ("jj (codeteam wrapper): neither JJ_CONFIG nor CODETEAM_MANIFEST is set, "
                            "so no team jj config was found; jj not run\n")
