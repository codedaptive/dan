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


@pytest.mark.parametrize("remote,mirror_on,mirror_min,clause,included,excluded", [
    pytest.param(None, True, None, "(here and on origin)", (), (), id="default-origin"),
    pytest.param("https://x-access-token:ghp_SECRET@github.com/codedaptive/codeteam.git", True, None,
                 "(here and on https://github.com/codedaptive/codeteam.git)", (), ("ghp_SECRET",), id="https-credentials"),
    pytest.param("git@github.com:codedaptive/codeteam.git", True, None,
                 "(here and on git@github.com:codedaptive/codeteam.git)", (), (), id="scp-remote"),
    pytest.param("none", True, None, "(here)", (), ("here and on",), id="heads-off"),
    pytest.param(None, None, None, "finished work's branches go (here and on origin). Lines: ", (),
                 ("refs/backup", "backup mirror", "live work's"), id="mirror-default-off"),
    pytest.param("none", False, None, "finished work's branches go (here). Lines: ", (),
                 ("refs/backup", "backup mirror", "live work's"), id="mirror-off-heads-off"),
    pytest.param(None, True, 60, "(here and on origin)", ("copied hourly to refs/backup/*",), (), id="mirror-hourly-int"),
    pytest.param(None, True, 60.0, "(here and on origin)", ("copied hourly to refs/backup/*",), (), id="mirror-hourly-float"),
    pytest.param(None, True, 15, "(here and on origin)",
                 ("copied every 15 minutes to refs/backup/*",), ("hourly", "15.0"), id="mirror-15-int"),
    pytest.param(None, True, 15.0, "(here and on origin)",
                 ("copied every 15 minutes to refs/backup/*",), ("hourly", "15.0"), id="mirror-15-float"),
    pytest.param(None, True, 0, "(here and on origin)",
                 ("copied to refs/backup/* on the backup mirror (no scheduled push)",), ("hourly",), id="mirror-zero"),
    pytest.param(None, True, -5, "(here and on origin)",
                 ("copied to refs/backup/* on the backup mirror (no scheduled push)",), ("hourly",), id="mirror-negative"),
    pytest.param(None, False, 15, "finished work's branches go (here and on origin). Lines: ", (),
                 ("refs/backup", "backup mirror", "live work's", "every 15 minutes", "no scheduled push"),
                 id="mirror-off-15"),
])
def test_patrol_text(remote, mirror_on, mirror_min, clause, included, excluded):
    kwargs = {} if mirror_on is None else {"mirror_on": mirror_on}
    if mirror_min is not None:
        kwargs["mirror_min"] = mirror_min
    result = patrol_text(remote, **kwargs)
    assert "(here and on the heads remote)" in TEXT
    if mirror_on and mirror_min in (None, 60):
        assert result == TEXT.replace("(here and on the heads remote)", clause)
    elif not mirror_on:
        assert result.endswith(clause)
    else:
        assert clause in result
    assert "GitHub" not in TEXT
    assert all(text in result for text in included)
    assert all(text not in result for text in excluded)
