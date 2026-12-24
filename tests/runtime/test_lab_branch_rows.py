# codechi:test zut
from types import SimpleNamespace


def team(*, lab):
    return SimpleNamespace(base="main", integration="integration", exchange="exchange", lab=lab, m={})


def test_a_lab_without_landing_keeps_its_lane_rows(runtime_session):
    rows = runtime_session.branch_rows(team(lab=True))
    assert "Lanes squash their work onto it" in rows and "Work order tree" not in rows
