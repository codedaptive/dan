# codechi:test zut
import pytest

from dan.model.plugin_install_path import plugin_install_path


@pytest.mark.parametrize(
    "record_text, plugin, expected",
    [
        (
            '{"version":2,"plugins":{"mootx01@mootx01":[{"installPath":"/home/u/.claude/plugins/cache/mootx01/mootx01/1.1.0"}]}}',
            "mootx01",
            "/home/u/.claude/plugins/cache/mootx01/mootx01/1.1.0",
        ),
        ('{"plugins":{"mootx01@other-market":[{"installPath":"/a"}]}}', "mootx01", "/a"),
        ('{"plugins":{"mootx01@m":[{},{"installPath":"/b"}]}}', "mootx01", "/b"),
        ('{"version":2,"plugins":{}}', "mootx01", None),
        ('{"plugins":{"mootx01-extra@mootx01":[{"installPath":"/a"}]}}', "mootx01", None),
        ('{"plugins":{"other@mootx01":[{"installPath":"/a"}]}}', "mootx01", None),
        (None, "mootx01", None),
        ("not json", "mootx01", None),
        ("[]", "mootx01", None),
        ('{"plugins":[]}', "mootx01", None),
        ('{"plugins":{"mootx01@m":[{}]}}', "mootx01", None),
    ],
)
def test_plugin_install_path(record_text, plugin, expected):
    assert plugin_install_path(record_text, plugin) == expected
