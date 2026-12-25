# codechi:test zut
from pathlib import Path

import pytest

from dan.paths.completion_clean_argv import completion_clean_argv


@pytest.mark.parametrize(
    ("folder", "home", "root_makefile", "expected"),
    [
        ("/w/zwt/shared", "/h/codeteam", True, ["make", "--no-print-directory", "-C", "/w/zwt/shared", "clean"]),
        ("/w/zwt/shared", "/h/codeteam", False, ["make", "--no-print-directory", "-C", "/w/zwt/shared", "-f", "/h/codeteam/zone/zone.mk", "zone-clean"]),
        (Path("/w/my tree"), Path("/h/code team"), True, ["make", "--no-print-directory", "-C", "/w/my tree", "clean"]),
        (Path("/w/my tree"), Path("/h/code team"), False, ["make", "--no-print-directory", "-C", "/w/my tree", "-f", "/h/code team/zone/zone.mk", "zone-clean"]),
    ],
)
def test_completion_clean_argv(folder, home, root_makefile, expected):
    assert completion_clean_argv(folder, home, root_makefile) == expected
