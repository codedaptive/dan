# codechi:test zit
from types import SimpleNamespace
import pytest

from dan.failures.frames import failure_frames
from dan.failures.frames_text import frames_text
from dan.failures.words import failure_words


@pytest.mark.parametrize("text,expected", [
    ('File "src/a.py", line 12, in f', [("src/a.py", 12)]),
    ('src/a.py:12: AssertionError', [("src/a.py", 12)]),
    ('  --> src/a.py:12:5', [("src/a.py", 12)]),
    ('panicked at src/a.py:12:5:', [("src/a.py", 12)]),
    ('/root/A.swift:7:3: error: failure', [("/root/A.swift", 7)]),
    ('/external.py:2: error\nmissing.py:3: error', [("/external.py", 2), ("missing.py", 3)]),
    ('b.py:4: error\na.py:3: error\nb.py:4:5: error\na.py:8: error', [("b.py", 4), ("a.py", 3), ("a.py", 8)]),
])
def test_failure_frames(text, expected):
    assert failure_frames(text) == expected


def test_absolute_frame_inside_tree(shared_files, tmp_path):
    from dan.integration.queue_batch import _inside

    source = tmp_path / "A.swift"
    shared_files.touch(source)
    assert _inside(SimpleNamespace(files=shared_files), tmp_path, str(source)) == "A.swift"


def test_frames_text():
    assert frames_text([["a.py", 2], ["b.py", None]]) == "a.py:2, b.py"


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
