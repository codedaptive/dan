# codechi:test zut
"""The pure touches_zone case of the v5.5 seat contract, using its path rule."""

import pytest
from dan.landing.reach.paths import touches_zone


@pytest.mark.parametrize(
    "path, expected",
    [
        pytest.param("extras/a.txt", True, id="glob"),
        pytest.param("extras/a.md", False, id="extension"),
        pytest.param("other/a.txt", False, id="other"),
        pytest.param("EXTRAS/a.txt", False, id="case"),
        pytest.param("src/a.txt", True, id="directory"),
        pytest.param("src-other/a.txt", False, id="directory-prefix"),
        pytest.param("extras/sub/a.txt", True, id="nested-glob"),
    ],
)
def test_touches_zone_globs_and_directories(path, expected):
    zones = {"app": ["extras/*.txt", "src"]}
    assert touches_zone(zones, [path], "app") is expected
