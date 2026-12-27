# codechi:test zut

import pytest

from dan.hooks.words.tokens import tokens


@pytest.mark.parametrize("command", [
    pytest.param("cat <<E <<F\necho 'a\nE\nF\ntouch f\necho 'b\n", id="second-heredoc-body-quote"),
    pytest.param("cat <<E]\necho 'a\nE\ntouch f\necho 'b\n", id="delimiter-tail-body-quote"),
    pytest.param("cat <<E; a=(\necho 'a\nE\ntouch f\necho 'b\n", id="array-tail-body-quote"),
    pytest.param("cat <<E; a[1]\necho 'a\nE\ntouch f\necho 'b\n", id="subscript-tail-body-quote"),
    pytest.param("cat <<E \\\necho 'a\nE\ntouch f\necho 'b\n", id="backslash-tail-body-quote"),
    pytest.param('cat <<E "x\necho \'a\nE\ntouch f\necho \'b\n"', id="open-tail-body-quote"),
    pytest.param("cat <<E <<F\nE\necho 'x\nF\ntouch f\necho 'y\n", id="later-body-quote"),
    pytest.param("cat <<E 'x\nbody\nE\ntouch f\necho x'\n", id="open-tail-quote-free-body"),
    pytest.param('cat <<E <<F\necho "a\nE\nF\ntouch f\necho "b\n', id="second-heredoc-body-double-quote"),
    pytest.param("cat <<E <<F\necho `a\nE\nF\ntouch f\necho `b\n", id="second-heredoc-body-backtick"),
    pytest.param("echo $(cat <<E\nbody\nE\n())\necho 'a\ntouch f\necho 'b\n", id="substitution-quote-after-span"),
    pytest.param('cat <<E; echo "abc\n$(git branch -D zone/x)\nE\n"', id="open-quote-on-opener"),
])
def test_tokens_doubt_unreadable(command):
    with pytest.raises(ValueError, match="doubtful here-doc opener"):
        tokens(command)


@pytest.mark.parametrize("command,expected", [
    pytest.param('git commit -m "$(cat <<\'E\'\nit\'s "here"\nE\n)"',
                 ["git", "commit", "-m", "$(cat <<'E'\n)"], id="house-form-stripped"),
    pytest.param("cat <<'E' > f\nit's \"x\"\nE\necho done",
                 ["cat", "<<", "E", ">", "f", ";", "echo", "done"], id="plain-heredoc-stripped"),
    pytest.param("cat <<E <<F\nbody\nE\nF\ntouch f",
                 ["cat", "<<", "E", "<<", "F", ";", "body", ";", "E", ";", "F", ";", "touch", "f"],
                 id="doubt-without-quotes-kept"),
])
def test_tokens_doubt_kept_or_stripped(command, expected):
    assert tokens(command) == expected
