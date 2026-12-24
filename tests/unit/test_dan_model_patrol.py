# codechi:test zut
import pytest

from dan.model.patrol import TEXT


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
