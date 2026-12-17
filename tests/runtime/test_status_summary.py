# codechi:test zut
from types import SimpleNamespace

import pytest

COUNTS = {("main", "integration"): "3", ("integration", "exchange"): "2"}
def ahead(lo, hi):
    return COUNTS[(lo, hi)]


@pytest.mark.parametrize("v55,expected", [
    (True, "p: integration is 3 ahead of main"),
    (False, "p: integration is 3 ahead of main; exchange is 2 ahead of integration"),
], ids=["v55", "off"])
def test_status_summary(runtime_session, v55, expected):
    team = SimpleNamespace(product="p", base="main", integration="integration", exchange="exchange",
                           m={"land": {"v55": v55}})
    assert runtime_session.status_summary(team, ahead) == expected
