# codechi:test zut
"""Tests `_pytest_args`: test-one's PYTEST_ARGS filter and its refusal."""
import pytest
from dan.zone._pytest_args import _pytest_args


@pytest.mark.parametrize("value,words", [
    pytest.param("-k 'a", None, id="unbalanced-quote"),
    pytest.param('-k "a or b"', ["-k", "a or b"], id="quoted-expression"),
])
def test_pytest_args(value, words, capsys):
    runs = [("py", "x"), ("sh", "y")]
    if words is None:
        with pytest.raises(SystemExit) as exc:
            _pytest_args(runs, {"PYTEST_ARGS": value})
        assert exc.value.code == 2
        assert any(line.startswith("zone-tool test-one: PYTEST_ARGS does not parse as shell words")
                   for line in capsys.readouterr().err.splitlines())
    else:
        kept, _, actual_words = _pytest_args(runs, {"PYTEST_ARGS": value})
        assert kept == [("py", "x")]
        assert actual_words == words
