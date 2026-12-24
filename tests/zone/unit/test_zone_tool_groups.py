# codechi:test rit
"""A run's test group: the test group variable, else make's GROUP (Orc-Moot #3982), else unit."""
import dan.zone.run_group as run_group
import pytest
from dan.paths.env_name import env_name


@pytest.mark.parametrize("test_group, group, expect", [
    (None, None, "unit"),
    (None, "integration", "integration"),
    (None, "  validation ", "validation"),
    ("integration", None, "integration"),
    ("validation", "unit", "validation"),
    ("  ", "integration", "integration"),
    ("  ", None, "unit"),
    (None, "  ", "unit"),
])
def test_group_reads_test_group_env_then_group(test_group, group, expect):
    env = {name: value for name, value in ((env_name("CODETEAM_TEST_GROUP"), test_group), ("GROUP", group))
           if value is not None}
    assert run_group.test_group(env) == expect
