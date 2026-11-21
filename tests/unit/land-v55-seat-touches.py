"""The pure touches_zone case of the v5.5 seat contract, run against bin/codeteam-land loaded directly."""
import importlib
import sys

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_seat_touches")


@pytest.mark.parametrize("path, expected", [
    pytest.param("extras/a.txt", True, id="glob"),
    pytest.param("extras/a.md", False, id="extension"),
    pytest.param("other/a.txt", False, id="other"),
    pytest.param("EXTRAS/a.txt", False, id="case"),
    pytest.param("src/a.txt", True, id="directory"),
    pytest.param("src-other/a.txt", False, id="directory-prefix"),
    pytest.param("extras/sub/a.txt", True, id="nested-glob"),
])
def test_touches_zone_globs_and_directories(path, expected):
    zones = {"app": ["extras/*.txt", "src"]}
    assert cl.touches_zone(zones, [path], "app") is expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
