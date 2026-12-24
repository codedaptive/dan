# codechi:test rit
"""The pytest selector matches node ids and names with the test_ prefix stripped."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.paths.env_name import env_name


@pytest.mark.parametrize("selector,kept", [
    ("", [0, 1, 2]), ("rit_", [0, 2]), ("other", [1]), ("absent", []),
])
def test_collection(selector, kept, monkeypatch, select_runtime_items):
    monkeypatch.setenv(env_name("CODETEAM_RIT_SELECTOR"), selector)
    items = [SimpleNamespace(nodeid="suite.py::" + name, name=name)
             for name in ("test_rit_a", "test_other", "test_param[rit_b]")]
    original = items.copy()
    config = Mock()
    select_runtime_items(config, items)
    assert items == [original[i] for i in kept]
    if selector:
        config.hook.pytest_deselected.assert_called_once_with(items=[i for i in original if i not in items])
    else:
        config.hook.pytest_deselected.assert_not_called()
