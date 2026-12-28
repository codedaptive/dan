# codechi:test zut
import pytest

from dan.model.patrol import TEXT
from dan.model.patrol_text import patrol_text


@pytest.mark.parametrize("label,tokens", [
    pytest.param("HELD ON PURPOSE", ("information only", "no action"), id="held-on-purpose-needs-no-action"),
    pytest.param("BRANCHES", ("refs/backup/* on the backup mirror", "never pushed to its branches"),
                 id="branches-backups-on-the-mirror"),
])
def test_text(label, tokens):
    assert label in TEXT
    section = TEXT.split(label, 1)[1].split(". ", 1)[0]
    for token in tokens:
        assert token in section


@pytest.mark.parametrize("remote,mirror_on,clause,excluded", [
    pytest.param(None, True, "(here and on origin)", (), id="default-origin"),
    pytest.param("https://x-access-token:ghp_SECRET@github.com/codedaptive/codeteam.git", True,
                 "(here and on https://github.com/codedaptive/codeteam.git)", ("ghp_SECRET",), id="https-credentials"),
    pytest.param("git@github.com:codedaptive/codeteam.git", True, "(here and on git@github.com:codedaptive/codeteam.git)",
                 (), id="scp-remote"),
    pytest.param("none", True, "(here)", ("here and on",), id="heads-off"),
    pytest.param(None, None, "finished work's branches go (here and on origin). Lines: ",
                 ("refs/backup", "backup mirror", "copied hourly"), id="mirror-default-off"),
    pytest.param("none", False, "finished work's branches go (here). Lines: ",
                 ("refs/backup", "backup mirror", "copied hourly"), id="mirror-off-heads-off"),
])
def test_patrol_text(remote, mirror_on, clause, excluded):
    result = patrol_text(remote) if mirror_on is None else patrol_text(remote, mirror_on=mirror_on)
    assert "(here and on the heads remote)" in TEXT
    if mirror_on:
        assert result == TEXT.replace("(here and on the heads remote)", clause)
    else:
        assert result.endswith(clause)
    assert "GitHub" not in TEXT
    assert all(text not in result for text in excluded)
