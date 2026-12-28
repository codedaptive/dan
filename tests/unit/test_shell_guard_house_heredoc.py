# codechi:test zut

import pytest

from dan.hooks.words.house_heredoc import house_heredoc
from dan.hooks.words.shell_reader import ShellReader


@pytest.mark.parametrize("cmd,expected", [
    pytest.param('git commit -m "$(cat <<\'EOF\'\nmessage\nEOF\n)"', 17, id="git-m"),
    pytest.param('git commit --message "$(cat <<\'EOF\'\nmessage\nEOF\n)"', 24, id="git-message"),
    pytest.param('ccwuji save "$(cat <<\'EOF\'\nmessage\nEOF\n)"', 15, id="ccwuji-save"),
    pytest.param('codeteam say M general X NOTE Y "$(cat <<\'EOF\'\nmessage\nEOF\n)"', 35, id="codeteam-say"),
    pytest.param('codeteam2 say --no-wake M general X NOTE Y "$(cat <<\'EOF\'\nmessage\nEOF\n)"', 46, id="codeteam2-say-no-wake"),
    pytest.param('ccdan say M general X NOTE Y "$(cat <<\'EOF\'\nmessage\nEOF\n)"', 32, id="ccdan-say"),
    pytest.param('bash -c "$(cat <<\'EOF\'\nmessage\nEOF\n)"', None, id="bash-c"),
    pytest.param('eval "$(cat <<\'EOF\'\nmessage\nEOF\n)"', None, id="eval"),
    pytest.param('frob "$(cat <<\'EOF\'\nmessage\nEOF\n)"', None, id="unknown-command"),
    pytest.param("git commit -m $(cat <<'EOF'\nmessage\nEOF\n)", None, id="unquoted-substitution"),
    pytest.param('git commit -m "x $(cat <<\'EOF\'\nmessage\nEOF\n)"', None, id="partial-argument"),
    pytest.param('ccwuji save a "$(cat <<\'EOF\'\nmessage\nEOF\n)"', None, id="extra-ccwuji-operand"),
    pytest.param('git commit -m "$(cat <<EOF\nmessage\nEOF\n)"', None, id="unquoted-delimiter"),
    pytest.param('git commit -m "$(cat <<\'EOF\' extra\nmessage\nEOF\n)"', None, id="opener-extra-text"),
    pytest.param('ccwuji save "$(cat <<\'EOF\'\nmessage\nEOF\n)" x', None, id="extra-after-close"),
    pytest.param('codeteam say M general X NOTE "$(cat <<\'EOF\'\nmessage\nEOF\n)"', None, id="say-four-positionals"),
])
def test_house_heredoc(cmd, expected):
    match = ShellReader.HEREDOC.match(cmd, cmd.index("<<"))
    assert match is not None
    assert house_heredoc(cmd, match) == expected
