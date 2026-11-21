"""zone-tool and D281's test groups when the repo's own Makefile reads GROUP (Orc-Moot #3982, 2026-11-12).

moot's test-one reads GROUP, and its Package.swift declares the integration and validation test targets only for
their GROUP. make exports a command-line GROUP=integration to zone-tool and to the queued job, but zone-tool read
only CODETEAM_TEST_GROUP, so the record of such a run said group "unit" (and counted as unit proof at its commit),
and a clean check of the unit targets answered for a GROUP=integration run at the same code.
"""

import pytest

import zone_tool.run_group as run_group
from zone_tool._key_groups import _key_groups
from zone_tool._key_parts import _key_parts


@pytest.fixture
def env(monkeypatch):
    for name in ("CODETEAM_TEST_GROUP", "GROUP", "ZONE_CHECK", "CODETEAM_OWNS"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


@pytest.mark.parametrize("test_group, group, expect", [
    (None, None, "unit"),
    (None, "integration", "integration"),
    (None, "  validation ", "validation"),
    ("integration", None, "integration"),
    ("validation", "unit", "validation"),
    ("  ", "integration", "integration"),
    (None, "  ", "unit"),
])
def test_group_reads_codeteam_test_group_then_group(env, test_group, group, expect):
    if test_group is not None:
        env.setenv("CODETEAM_TEST_GROUP", test_group)
    if group is not None:
        env.setenv("GROUP", group)
    assert run_group.test_group() == expect


def test_an_opt_in_word_is_not_a_filter_and_names_the_tests_covered():
    """zone.mk's env:NAME=value word (Orc-Moot #3989, D353): a run with an opt-in variable on is still a whole run of
    DIR, and a pass with it off never stands for one with it on (the FAIL guard compares these words)."""
    assert _key_parts("one pk/A   env:MOOT_X=1") == ("one", "pk/A", [])
    assert _key_parts("one pk/A --filter T env:MOOT_X=1") == ("one", "pk/A", ["--filter", "T"])
    assert _key_groups("one pk/A group=integration env:MOOT_X=1") == ("env:MOOT_X=1", "group=integration")
    assert _key_groups("one pk/A env:MOOT_X=1") != _key_groups("one pk/A")

