# codechi:test zit
import pytest

from dan.failures.words import failure_words


@pytest.mark.parametrize("text,expected", [
    ("\x1b[31mFAIL x.py y.py (exit 1)\x1b[0m", ["x.py", "y.py"]),
    ("FAILED src/t.py::test_a - assert", ["src/t.py"]),
    ("ERROR src/b.py", ["src/b.py"]),
    ("FAIL (exit 1)", []),
    ("nothing failed", None),
])
def test_failure_words(text, expected):
    assert failure_words(text) == expected


def test_pytest_failure_words():
    assert failure_words("FAIL file.py (exit 1)", pytest_only=True) is None
    assert failure_words("ERROR x.py::one", pytest_only=True) == ["x.py"]
