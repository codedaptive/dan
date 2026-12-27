from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.landing.folders.checkpoint_remote import checkpoint_remote
from dan.landing.folders.missing_remote import MissingRemote
from dan.landing.folders.zone_push_ref import zone_push_ref


@pytest.mark.parametrize("develop,zone,base,expected", [
    ("develop-1.x", "land", None, "zone/1.x/land"),
    ("main", "land", None, "zone/main/land"),
    ("develop-1.x", "land", "0123456789abcdef0123456789abcdef01234567",
     "zone-replay/1.x/land/0123456789ab"),
])
def test_zone_push_ref(develop, zone, base, expected):
    assert zone_push_ref(develop, zone, base) == expected


@pytest.mark.parametrize("manifest,configured,expected,missing", [
    ({"local_only": True}, {}, None, None),
    ({"heads_remote": "none"}, {}, None, None),
    ({"local_only": True, "heads_remote": "backup"}, {}, None, None),
    ({"heads_remote": "backup"}, {"remote.backup.url": b"https://example.com/repo.git\n"}, "backup", None),
    ({"heads_remote": "nosuch"}, {}, None, "nosuch"),
    ({}, {}, None, "origin"),
])
def test_checkpoint_remote(manifest, configured, expected, missing):
    def run(argv, **kwargs):
        url = configured.get(argv[-1], b"")
        return SimpleNamespace(returncode=0 if url else 1, stdout=url, stderr=b"")

    ports = SimpleNamespace(proc=SimpleNamespace(run=run), environment=dict)
    team = SimpleNamespace(m=manifest, repo=Path("/repo"))
    if missing:
        with pytest.raises(MissingRemote) as error:
            checkpoint_remote(ports, team)
        assert error.value.remote == missing
    else:
        assert checkpoint_remote(ports, team) == expected
