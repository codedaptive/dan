import importlib
from pathlib import Path
import sys

import pytest


@pytest.fixture
def wrapper(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "share"))
    try:
        yield importlib.import_module("jj_wrapper_main")
    finally:
        for name in ("jj_env", "team_jj_config", "jj_wrapper_main", "codeteam_jj"):
            sys.modules.pop(name, None)


def test_missing_config_is_refused_with_wrapper_diagnostic(wrapper, tmp_path, capsys):
    calls = []
    result = wrapper.jj_wrapper_main(["status"], {}, me=str(tmp_path / "wrapper"),
                                     jj="/real/jj", execve=lambda *args: calls.append(args))
    assert result == 2
    assert calls == []
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ("jj (codeteam wrapper): neither JJ_CONFIG nor CODETEAM_MANIFEST is set, "
                            "so no team jj config was found; jj not run\n")
