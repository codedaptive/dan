from pathlib import Path

import pytest


@pytest.mark.parametrize("history", [pytest.param(None, id="jj"), pytest.param("ccwuji", id="ccwuji")])
def test_zone_role_history(v55_history_role, role_team, history):
    text = v55_history_role("zone", history)
    if history:
        for token in ('ccwuji save "<sentence>"', "ccwuji absorb", "ccwuji resolve", "ccwuji status",
                      "ccwuji log", "git diff", "git log", "Wuji-Change-Id"):
            assert token in text
        for token in ("jj commit", "jj status", "jj diff", "jj log", "jj resolve", "jj absorb", "jj wrapper",
                      "ccwuji undo", "gap 6", " fold cli", "--wo <wo>", "<start>..@", "jj squash --from"):
            assert token not in text
    else:
        assert "`/fixture/tools/bin/codeteam-land /fixture/team.toml absorb <wo>`" in text
        assert "jj absorb --into" not in text
        assert "<start>..@" not in text
        assert "Never `jj absorb`," in text
    golden = Path(__file__).parent / f"golden/role_history_{history or 'jj'}_zone.md"
    assert text.replace(str(role_team.home), "/fixture/home") == golden.read_text()
    assert "{{" not in text


@pytest.mark.parametrize("history", [pytest.param(None, id="jj"), pytest.param("ccwuji", id="ccwuji")])
def test_kong_role_history(v55_history_role, role_team, history):
    text = v55_history_role("kong", history)
    if history:
        for token in ("Wuji-Change-Id", "ccwuji rereview", 'ccwuji save "<sentence>"'):
            assert token in text
        for token in ("jj wrapper", "jj squash --from", "jj workspace remove", "jj interdiff", "jj makes it visible"):
            assert token not in text
    golden = Path(__file__).parent / f"golden/role_history_{history or 'jj'}_kong.md"
    assert text.replace(str(role_team.home), "/fixture/home") == golden.read_text()
    assert "{{" not in text


@pytest.mark.parametrize("history", [pytest.param(None, id="jj"), pytest.param("ccwuji", id="ccwuji")])
def test_nagatha_role_history(v55_history_role, role_team, history):
    text = v55_history_role("nagatha", history)
    if history:
        for token in ("Wuji-Change-Id", 'ccwuji save "<sentence>"'):
            assert token in text
        assert "jj wrapper" not in text
    golden = Path(__file__).parent / f"golden/role_history_{history or 'jj'}_nagatha.md"
    assert text.replace(str(role_team.home), "/fixture/home") == golden.read_text()
    assert "{{" not in text
