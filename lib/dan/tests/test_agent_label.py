# codechi:test zut
from pathlib import Path

import pytest

from dan.model.agent_label import agent_label


@pytest.mark.parametrize("manifest,kind,expected", [
    (Path("/x/teams/dan-2x.toml"), "minute", "com.codeteam.dan.dan-2x.minute"),
    (Path("a.b.toml"), "loop", "com.codeteam.dan.a.b.loop"),
])
def test_agent_label(manifest, kind, expected):
    assert agent_label(manifest, kind) == expected
