# codechi:test zut
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.integration.interface_blast import interface_blast


@pytest.mark.parametrize("base,response,expected,detail,check_command", [
    pytest.param("base123", SimpleNamespace(stdout='{"seeds": []}', stderr=""), None, None, True, id="command"),
    pytest.param("base", SimpleNamespace(stdout='{"seeds": [{"name": "own"}]}', stderr=""),
                 {"seeds": [{"name": "own"}]}, None, False, id="parsed"),
    pytest.param("base", SimpleNamespace(stdout="bad json", stderr="  no index  \n"),
                 {}, "blast gave no answer (no index?): no index", False, id="stderr"),
    pytest.param("base", SimpleNamespace(stdout="  not json \n", stderr=""),
                 {}, "blast gave no answer (no index?): not json", False, id="stdout"),
    pytest.param("base", SimpleNamespace(stdout="invalid", stderr="discard" + "x" * 200),
                 {}, "blast gave no answer (no index?): " + "x" * 200, False, id="tail"),
    pytest.param("base", SimpleNamespace(stdout="", stderr="✗ no CodeGraph index at /tree — run `ccting init` first\n"),
                 {}, "blast gave no answer (no index?): ✗ no CodeGraph index at /tree — run `ccting init` first",
                 False, id="not-initialized"),
    pytest.param("base", FileNotFoundError(2, "No such file or directory", "ccting"),
                 {}, "No such file or directory", False, id="missing-binary"),
])
def test_interface_blast(base, response, expected, detail, check_command):
    run = Mock(side_effect=response) if isinstance(response, OSError) else Mock(return_value=response)
    try:
        data, error = interface_blast("ccting", "/tree", base, run=run)
    except OSError as exc:
        data, error = None, str(exc)
    if check_command:
        run.assert_called_once_with(["ccting", "blast", "-b", "base123", "-f", "json", "-p", "/tree"])
    else:
        assert data == expected
        if detail is None:
            assert error is None
        elif isinstance(response, OSError):
            assert error.startswith("blast gave no answer (no index?): ")
            assert detail in error
        else:
            assert error == detail
