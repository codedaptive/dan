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


@pytest.mark.parametrize("remote,clause,excluded", [
    pytest.param(None, "(here and on origin)", (), id="default-origin"),
    pytest.param("https://x-access-token:ghp_SECRET@github.com/codedaptive/codeteam.git",
                 "(here and on https://github.com/codedaptive/codeteam.git)", ("ghp_SECRET",), id="https-credentials"),
    pytest.param("git@github.com:codedaptive/codeteam.git", "(here and on git@github.com:codedaptive/codeteam.git)",
                 (), id="scp-remote"),
    pytest.param("none", "(here)", ("here and on",), id="heads-off"),
])
def test_patrol_text(remote, clause, excluded):
    result = patrol_text(remote)
    assert "(here and on the heads remote)" in TEXT
    assert result == TEXT.replace("(here and on the heads remote)", clause)
    assert "GitHub" not in TEXT
    assert all(text not in result for text in excluded)
