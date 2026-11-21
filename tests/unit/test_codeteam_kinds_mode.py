import pytest

import codeteam_kinds_mode as module


@pytest.mark.parametrize("environ, expected", [
    ({"CODETEAM_KINDS_BY_NAME": "1"}, "by-name"),
    ({"CODETEAM_KINDS_BY_NAME": " 1 "}, "by-name"),
    ({"CODETEAM_KINDS_BY_NAME": "1\n"}, "by-name"),
    ({}, None),
    ({"CODETEAM_KINDS_BY_NAME": ""}, None),
    ({"CODETEAM_KINDS_BY_NAME": "0"}, None),
    ({"CODETEAM_KINDS_BY_NAME": "yes"}, None),
    ({"CODETEAM_KINDS_BY_NAME": "true"}, None),
    ({"CODETEAM_KINDS_BY_NAME": "11"}, None),
    ({"KINDS_BY_NAME": "1"}, None),
], ids=["one", "space-padded", "newline-padded", "missing", "empty", "zero", "yes", "true", "eleven", "wrong-key"])
def test_only_exactly_one_after_strip_turns_kinds_on(environ, expected):
    assert module.kinds_mode(environ) == expected
