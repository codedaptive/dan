# codechi:test zut
import pytest

from dan.zone.whole_run_group import whole_run_group


@pytest.mark.parametrize("words, expected", [
    pytest.param(["test-group=", "group=integration"], "integration", id="empty-test-group-falls-back"),
    pytest.param(["test-group="], "unit", id="empty-test-group-defaults-unit"),
    pytest.param(["test-group=validation", "group=integration"], "validation", id="test-group-precedence"),
])
def test_whole_run_group(words, expected):
    assert whole_run_group(words) == expected
