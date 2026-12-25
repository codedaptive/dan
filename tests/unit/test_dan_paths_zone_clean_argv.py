# codechi:test zut
from pathlib import Path

import pytest

from dan.paths.zone_clean_argv import zone_clean_argv


@pytest.mark.parametrize(
    ("folder", "home", "expected"),
    [
        ("/w/zwt/shared", "/h/codeteam", ["make", "--no-print-directory", "-C", "/w/zwt/shared", "-f", "/h/codeteam/zone/zone.mk", "zone-clean"]),
        (Path("/w/my tree"), Path("/h/code team"), ["make", "--no-print-directory", "-C", "/w/my tree", "-f", "/h/code team/zone/zone.mk", "zone-clean"]),
        ("tree", "rel/home", ["make", "--no-print-directory", "-C", "tree", "-f", "rel/home/zone/zone.mk", "zone-clean"]),
    ],
)
def test_zone_clean_argv(folder, home, expected):
    assert zone_clean_argv(folder, home) == expected
