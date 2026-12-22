# codechi:test zut
import pytest

from dan.manifest.memory_backend import MemoryBackend
from dan.model.errors import JjError


@pytest.mark.parametrize(
    "team, expected, error_parts",
    [
        ({}, None, ()),
        ({"memory": {}}, None, ()),
        ({"memory": {"backend": "moot"}}, "moot", ()),
        ({"memory": {"backend": "files"}}, "files", ()),
        ({"memory": {"backend": "sqlite"}}, None, ("team.toml", "sqlite")),
        ({"memory": "moot"}, None, ("team.toml",)),
    ],
)
def test_key(team, expected, error_parts):
    if error_parts:
        with pytest.raises(JjError) as error:
            MemoryBackend.key(team, "team.toml")
        for part in error_parts:
            assert part in str(error.value)
    else:
        assert MemoryBackend.key(team, "team.toml") == expected


@pytest.mark.parametrize(
    "text, expected",
    [
        (None, False),
        ("not json", False),
        ('{"version":2,"plugins":{}}', False),
        ('{"version":2,"plugins":{"mootx01@mootx01":[{}]}}', True),
        ('{"plugins":{"mootx01@other-market":[{}]}}', True),
        ('{"plugins":{"mootx01-extra@mootx01":[{}]}}', False),
        ('{"plugins":{"other@mootx01":[{}]}}', False),
        ("[]", False),
    ],
)
def test_plugin_present(text, expected):
    assert MemoryBackend.plugin_present(text) is expected


@pytest.mark.parametrize(
    "key, word, present, expected",
    [
        ("files", "moot", True, "files"),
        ("moot", None, False, "moot"),
        (None, "files", True, "files"),
        (None, "moot", False, "moot"),
        (None, None, True, "moot"),
        (None, None, False, "files"),
    ],
)
def test_choose(key, word, present, expected):
    assert MemoryBackend.choose(key, word, present) == expected
