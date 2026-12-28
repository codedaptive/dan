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
    pytest.param("x=$(cat <<EOF\nprint('hi')\nEOF\n)\ntouch f", id="unquoted-delimiter-balanced-body"),
    pytest.param("x=$(cat <<'EOF'\nprint('hi')\nEOF\n); echo 'y'", id="quoted-delimiter-quote-after"),
    pytest.param("x=$(cat <<'EOF'\n`echo hi`\nEOF\n)\ntouch f", id="quoted-delimiter-body-backtick"),
    pytest.param("x=$(cat <<'EOF'\nit's\nEOF\n)\ntouch f", id="quoted-delimiter-unbalanced-body"),
    pytest.param("x=`cat <<'EOF'\nprint('hi')\nEOF\n`\ntouch f", id="backtick-closer-balanced-body"),
    pytest.param("x=$(cat <<'EOF'\n\"$(echo ')\"\n')\")\ntouch f\n'\nEOF\n)\n", id="bash32-substitution-in-double-quotes"),
    pytest.param("x=$(cat <<'EOF'\n\"${y:-'}\"\n'}\")\ntouch f\n'\nEOF\n)\n", id="bash32-brace-in-double-quotes"),
    pytest.param("x=$(cat <<'EOF'\n# '\n)\ntouch f\n'\nEOF\n)\n", id="bash32-comment-quote"),
    pytest.param("x=$(cat <<'EOF'\n)\n<<'Y'\n'\nY\ntouch f\n'\nEOF\n)\n", id="bash32-nested-heredoc"),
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


@pytest.mark.parametrize("command,tail", [
    pytest.param("x=$(python3 - <<'EOF'\nprint('hi')\nEOF\n)\ntouch f", [";", "touch", "f"], id="body-single-quotes"),
    pytest.param('x=$(python3 - <<\'EOF\'\nprint("hi")\nEOF\n)\ntouch f', [";", "touch", "f"], id="body-double-quotes"),
    pytest.param("x=$(python3 - <<'EOF'\nprint('hi\nthere')\nEOF\n)\ntouch f", [";", "touch", "f"], id="body-multiline-quote"),
    pytest.param('x=$(python3 - <<"EOF"\nprint(\'hi\')\nEOF\n)\ntouch f', [";", "touch", "f"], id="double-quoted-delimiter"),
    pytest.param("x=$(python3 - <<-'EOF'\n\tprint('hi')\n\tEOF\n)\ntouch f", [";", "touch", "f"], id="dash-tab-indented"),
])
def test_tokens_doubt_relaxed(command, tail):
    words = tokens(command)
    assert "print" in words
    assert words[-len(tail):] == tail
