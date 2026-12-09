import pytest

# SPEC v5.5 §11 step 7: every team is on ccwuji, and a manifest with no `[land] history` key means ccwuji.
HISTORY = [pytest.param(None, id="absent"), pytest.param("ccwuji", id="ccwuji")]


@pytest.mark.parametrize("history", HISTORY)
def test_zone_role_history(v55_history_role, history):
    text = v55_history_role("zone", history)
    for token in ('ccwuji save "<sentence>"', "ccwuji absorb", "ccwuji resolve", "ccwuji status",
                  "ccwuji log", "git diff", "git log", "Wuji-Change-Id"):
        assert token in text
    for token in ("jj commit", "jj status", "jj diff", "jj log", "jj resolve", "jj absorb", "jj wrapper",
                  "ccwuji undo", "gap 6", " fold cli", "--wo <wo>", "<start>..@", "jj squash --from", "`jj`"):
        assert token not in text
    assert "{{" not in text


@pytest.mark.parametrize("history", HISTORY)
def test_kong_role_history(v55_history_role, history):
    text = v55_history_role("kong", history)
    for token in ("Wuji-Change-Id", "ccwuji rereview", 'ccwuji save "<sentence>"'):
        assert token in text
    for token in ("jj wrapper", "jj squash --from", "jj workspace remove", "jj interdiff"):
        assert token not in text
    assert "{{" not in text


@pytest.mark.parametrize("history", HISTORY)
def test_nagatha_role_history(v55_history_role, history):
    text = v55_history_role("nagatha", history)
    for token in ("Wuji-Change-Id", 'ccwuji save "<sentence>"'):
        assert token in text
    assert "jj wrapper" not in text
    assert "{{" not in text
