import pytest

from dan.policy.changed_transcripts import changed_transcripts


@pytest.mark.parametrize("stats, seen, expected", [
    ({"b": (10, 100), "a": (20, 200)}, {},
     (["b", "a"], {"b": (10, 100), "a": (20, 200)})),
    ({"a": (10, 100)}, {"a": (10, 100)}, ([], {"a": (10, 100)})),
    ({"a": (11, 100)}, {"a": (10, 100)}, (["a"], {"a": (11, 100)})),
    ({"a": (10, 101)}, {"a": (10, 100)}, (["a"], {"a": (10, 101)})),
    ({"a": (10, 100)}, {"a": (10, 100), "gone": (20, 200)},
     ([], {"a": (10, 100)})),
    ({"a": (10, 100), "new": (20, 200)}, {"a": (10, 100)},
     (["new"], {"a": (10, 100), "new": (20, 200)})),
])
def test_changed_transcripts(stats, seen, expected):
    assert changed_transcripts(stats, seen) == expected
