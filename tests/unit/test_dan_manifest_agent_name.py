# codechi:test zut
import pytest

from dan.manifest.agent_name import agent_name
from dan.manifest.agent_name_legacy import agent_name_legacy


@pytest.mark.parametrize("product,key,expected", [
    ("dan-2x", "Designer-Dan2x", "dan-2x-designer"),
    ("dan-2x", "Director-Dan2x", "dan-2x-director"),
    ("dan-2x", "orc", "dan-2x-orc"),
    ("codegraph", "Designer-Codegraph", "codegraph-designer"),
])
def test_agent_name(product, key, expected):
    assert agent_name(product, key) == expected


@pytest.mark.parametrize("product,key,expected", [
    ("dan-2x", "Designer-Dan2x", "dan-2x-designer-dan2x"),
    ("dan-2x", "orc", "dan-2x-orc"),
    ("codegraph", "Designer-Codegraph", "codegraph-designer"),
])
def test_agent_name_legacy(product, key, expected):
    assert agent_name_legacy(product, key) == expected
