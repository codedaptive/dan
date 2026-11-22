from jj_wrapper_main import jj_wrapper_main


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
