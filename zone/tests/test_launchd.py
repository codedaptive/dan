# codechi:test zit
"""Value semantics and legacy service names."""
import dataclasses

import pytest

from dan.model.jobs import old_label
from dan.model.queue import ReinstallResult


def test_result_is_frozen_and_success_reason_defaults_to_none():
    result = ReinstallResult(True)
    assert (result.installed, result.reason) == (True, None)
    with pytest.raises(dataclasses.FrozenInstanceError):
        result.installed = False


@pytest.mark.parametrize("label, expected", [
    pytest.param("com.codeteam.codeteam-land.x", "com.bob.codeteam-land.x", id="new-prefix"),
    pytest.param("com.bob.codeteam-land.x", None, id="old-prefix"),
    pytest.param("com.codeteamx.y", None, id="prefix-without-dot"),
])
def test_old_label(label, expected):
    if expected is None:
        with pytest.raises(ValueError):
            old_label(label)
    else:
        assert old_label(label) == expected
