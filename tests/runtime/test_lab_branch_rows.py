# codechi:test zut
from types import SimpleNamespace


def test_a_lab_without_landing_keeps_its_lane_rows(runtime_session):
    lab = SimpleNamespace(base="main", integration="integration", exchange="exchange", lab=True, m={})
    rows = runtime_session.branch_rows(lab)
    assert "Lanes squash their work onto it" in rows and "Work order tree" not in rows
