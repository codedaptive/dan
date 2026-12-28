import os

import pytest

from dan.adapters.launchd import Launchctl


@pytest.mark.parametrize("uid, expected", [(501, "gui/501"), (None, "gui/4242")])
def test_launchctl_domain(monkeypatch, uid, expected):
    launchctl = Launchctl(object(), object(), object(), uid=uid)
    monkeypatch.setattr(os, "getuid", lambda: 4242, raising=False)
    assert launchctl.domain == expected


def test_launchctl_constructs_without_getuid(monkeypatch):
    monkeypatch.delattr(os, "getuid", raising=False)
    assert isinstance(Launchctl(object(), object(), object()), Launchctl)
