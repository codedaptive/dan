# codechi:test zut
from types import SimpleNamespace

from dan.runtime.patrol import Patrol

def test_patrol_preamble_landing_backup_policy():
    patrol = Patrol(SimpleNamespace())
    assert "refs/backup/*" in patrol.patrol_preamble(SimpleNamespace(m={"land": {"enabled": True}}))
