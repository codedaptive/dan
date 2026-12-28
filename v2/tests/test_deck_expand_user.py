# codechi:test zut
from pathlib import Path

import pytest

from dan.deck.expand_user import expand_user
from dan.testing import scheduler as loop
from dan.testing.deck import fake_deck


@pytest.mark.parametrize("path,expected", [
    pytest.param("~nosuchuser/x", lambda: Path("~nosuchuser/x"), id="unknown-user"),
    pytest.param("~bad\0user/x", lambda: Path("~bad\0user/x"), id="nul-user"),
    pytest.param("~/x\0", lambda: Path("~/x\0"), id="nul-tail"),
    pytest.param("~/x", lambda: loop.files.home / "x", id="home"),
    pytest.param("/abs/x", lambda: Path("/abs/x"), id="absolute"),
])
def test_expand_user(path, expected):
    assert expand_user(fake_deck().files, path) == expected()
