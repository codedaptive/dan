# codechi:test zut
from types import SimpleNamespace

import pytest
from dan.runtime.patrol import Patrol


@pytest.mark.parametrize("manifest", [{"land": {"enabled": True}}, {}], ids=["landing", "non-landing"])
def test_patrol_preamble_names_no_backup(manifest):
    preamble = Patrol(SimpleNamespace()).patrol_preamble(SimpleNamespace(m=manifest))
    assert preamble.startswith("PATROL (codeteam, riding along): ")
    for token in ("HELD ON PURPOSE", "REBASED", "OLD LEAD", "LANDING REFUSED", "accept-positions"):
        assert token in preamble
    assert "refs/backup" not in preamble
