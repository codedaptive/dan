# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.buildq.slot.declared_levels import declared_levels


def _ports(top, text):
    def read_text(path):
        if text is None:
            raise FileNotFoundError(path)
        assert str(path) == "/t/jin.toml"
        return text
    return SimpleNamespace(cwd="/t/sub", git=SimpleNamespace(root=lambda cwd: top),
                           files=SimpleNamespace(read_text=read_text))


@pytest.mark.parametrize("top, text, expected", [
    pytest.param("/t\n", 'levels = ["zut", "zit", "rit"]\n[[zone]]\nname = "x"\n', ["zut", "zit", "rit"],
                 id="declared"),
    pytest.param("/t\n", None, None, id="missing"),
    pytest.param("/t\n", 'levels = [\n', None, id="unreadable"),
    pytest.param("/t\n", 'tools = ["git"]\n', None, id="no-levels"),
    pytest.param("", 'levels = ["zut"]\n', None, id="no-worktree"),
])
def test_declared_levels(top, text, expected):
    assert declared_levels(_ports(top, text)) == expected
