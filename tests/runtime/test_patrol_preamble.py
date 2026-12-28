# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.runtime.patrol import Patrol


@pytest.mark.parametrize("remote,token,excluded", [
    pytest.param(None, "(here and on origin)", None, id="default"),
    pytest.param("none", "(here)", "(here and on", id="off"),
    pytest.param("gh", "(here and on gh)", None, id="named"),
    pytest.param("/srv/heads.git", "(here)", "(here and on", id="path"),
    pytest.param("file:///srv/heads.git", "(here)", "(here and on", id="file-url"),
    pytest.param("~/heads.git", "(here)", "(here and on", id="home-path"),
    pytest.param("  gh  ", "(here and on gh)", None, id="padded-name"),
    pytest.param("https://host/x.git", "(here and on https://host/x.git)", None, id="https"),
    pytest.param("https://user:s3cr3t@github.com/o/r.git", "(here and on https://github.com/o/r.git)", "s3cr3t",
                 id="credentials"),
])
def test_patrol_preamble_names_backup_mirror_cases(remote, token, excluded):
    patrol = Patrol(SimpleNamespace())
    text = patrol.patrol_preamble(remote)
    assert token in text
    if excluded:
        assert excluded not in text


@pytest.mark.parametrize("options,contains_backup", [
    pytest.param({"mirror_on": True}, True, id="mirror-on"),
    pytest.param({"mirror_on": False}, False, id="mirror-off"),
    pytest.param({}, False, id="omitted"),
])
def test_patrol_preamble_backup_clause(options, contains_backup):
    text = Patrol(SimpleNamespace()).patrol_preamble("gh", **options)
    assert ("refs/backup/" in text) is contains_backup
