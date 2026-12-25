from types import SimpleNamespace

import pytest

from dan.landing.folders.checkpoint_remote import checkpoint_remote
from dan.landing.folders.zone_push_ref import zone_push_ref


@pytest.mark.parametrize("develop,zone,base,expected", [
    ("develop-1.x", "land", None, "zone/1.x/land"),
    ("main", "land", None, "zone/main/land"),
    ("develop-1.x", "land", "0123456789abcdef0123456789abcdef01234567",
     "zone-replay/1.x/land/0123456789ab"),
])
def test_zone_push_ref(develop, zone, base, expected):
    assert zone_push_ref(develop, zone, base) == expected


@pytest.mark.parametrize("manifest", [
    {"local_only": True},
    {"heads_remote": "none"},
])
def test_checkpoint_remote_off(manifest):
    assert checkpoint_remote(SimpleNamespace(), SimpleNamespace(m=manifest)) is None
