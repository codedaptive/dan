# codechi:test zut
import pytest

from dan.hooks.words.heredoc_texts import heredoc_texts


@pytest.mark.parametrize("command,expected", [
    pytest.param("cat <<EOF\nhello\nEOF\n", ["hello"], id="unquoted"),
    pytest.param("cat <<'EOF'\nhello\nEOF\n", [None], id="single-quoted"),
    pytest.param('cat <<"EOF"\nhello\nEOF\n', [None], id="double-quoted"),
    pytest.param("cat <<\\EOF\nhello\nEOF\n", [None], id="backslash-quoted"),
    pytest.param("cat <<A <<B\nfirst\nA\nsecond\nB\n", ["first", "second"], id="two-in-order"),
    pytest.param("echo $(cat <<EOF\nnested\nEOF\n)\n", [], id="nested-substitution"),
    pytest.param("echo hello\n", [], id="no-heredoc"),
    pytest.param('echo "<<X"; cat <<EOF\nreal\nEOF\n', ["real"], id="quoted-decoy"),
])
def test_heredoc_texts(command, expected):
    assert heredoc_texts(command) == expected
