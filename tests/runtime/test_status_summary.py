# codechi:test zut
from types import SimpleNamespace

import pytest

COUNTS = {("main", "integration"): "3", ("integration", "exchange"): "2"}
def ahead(lo, hi):
    return COUNTS[(lo, hi)]


@pytest.mark.parametrize("manifest,expected", [
    ({"land": {"enabled": True}}, "p: integration is 3 ahead of main"),
    ({}, "p: integration is 3 ahead of main; exchange is 2 ahead of integration"),
], ids=["landing", "non-landing"])
def test_status_summary(runtime_session, manifest, expected):
    team = SimpleNamespace(product="p", base="main", integration="integration", exchange="exchange",
                           m=manifest)
    assert runtime_session.status_summary(team, ahead) == expected
