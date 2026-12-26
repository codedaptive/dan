"""The zone guard judges say arguments but treats message bodies as data."""
# codechi:test rit

import pytest

from test_zone_guard_ref_wrappers import guard, scratch


@pytest.mark.parametrize("command,refused,token", [
    pytest.param('codeteam2 say M general X NOTE Y "git branch -D zone/x and rm -rf x"',
                 False, None, id="say-quoted-body"),
    pytest.param('codeteam2 --no-wake say M general X NOTE Y "git branch -D zone/x and rm -rf x"',
                 False, None, id="no-wake-before-say"),
    pytest.param('codeteam2 say --no-wake M general X NOTE Y "git branch -D zone/x and rm -rf x"',
                 False, None, id="no-wake-after-say"),
    pytest.param("codeteam2 say M general X NOTE Y git branch -D zone/x",
                 False, None, id="say-unquoted-body"),
    pytest.param("codeteam say M general X NOTE Y git branch -D zone/x",
                 False, None, id="v1-say-unquoted-body"),
    pytest.param('codeteam2 say M git push origin :zone/x "text"',
                 True, "zone/x", id="git-in-channel"),
    pytest.param('codeteam2 say M $G push origin :zone/x "text"',
                 True, "zone/x", id="rewritten-channel"),
    pytest.param('codeteam2 say M general X NOTE Y "$(git branch -D zone/x)"',
                 True, "zone/x", id="body-command-substitution"),
    pytest.param('codeteam2 say M general X NOTE Y "`git branch -D zone/x`"',
                 True, "zone/x", id="body-backticks"),
    pytest.param('codeteam2 say M "$(git branch -D zone/x)" X NOTE Y "text"',
                 True, "zone/x", id="channel-command-substitution"),
    pytest.param('codeteam2 say M general "`git branch -D zone/x`" NOTE Y "text"',
                 True, "zone/x", id="sender-backticks"),
    pytest.param("codeteam2 say M general X NOTE Y $(git branch -D zone/x)",
                 True, "zone/x", id="body-unquoted-substitution"),
    pytest.param('codeteam2 say M general X NOTE Y "text"; git branch -D zone/x',
                 True, "zone/x", id="chained-command"),
    pytest.param('codeteam2 nudge X "git branch -D zone/x"',
                 True, "zone/x", id="non-say-command"),
])
def test_say_body(guard, command, refused, token):
    guard(command, refused, token)
