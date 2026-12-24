# codechi:test zut
import pytest

from dan.manifest.with_keys import with_keys


@pytest.mark.parametrize(
    ("text", "top", "branches", "expected"),
    [
        pytest.param('old = "v"\n[other]\nx = 1\n', {"team": "café", "quote": 'a"b'}, {}, 'old = "v"\nteam = "café"\nquote = "a\\"b"\n[other]\nx = 1\n', id="top-before-table-json"),
        pytest.param('old = "v"', {"team": "a"}, {}, 'old = "v"\nteam = "a"\n', id="top-at-end-newline"),
        pytest.param('[branches] # existing\nold = "main"\n[other]\nx = 1\n', {}, {"base": "dev", "head": "feature"}, '[branches] # existing\nbase = "dev"\nhead = "feature"\nold = "main"\n[other]\nx = 1\n', id="existing-branches-comment"),
        pytest.param('team = "a"\n', {}, {"base": "main"}, 'team = "a"\n\n[branches]\nbase = "main"\n', id="append-branches"),
        pytest.param('team = "a"\n', {}, {}, 'team = "a"\n', id="empty-branches"),
    ],
)
def test_with_keys(text, top, branches, expected):
    assert with_keys(text, top, branches) == expected


@pytest.mark.parametrize(
    ("text", "top", "branches", "message"),
    [
        pytest.param('', {"team.name": "a"}, {}, "adding team answers would change other manifest values", id="changed-values"),
        pytest.param('bad = [\n', {}, {}, None, id="invalid-toml"),
    ],
)
def test_with_keys_errors(text, top, branches, message):
    with pytest.raises(ValueError) as error:
        with_keys(text, top, branches)
    if message is not None:
        assert str(error.value) == message
