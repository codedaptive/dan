"""shell_text.code_only blanks text the shell does not run while preserving offsets (D557)."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("shell_text", ROOT / "share" / "claude-hooks" / "shell_text.py")
shell_text = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shell_text)
code_only = shell_text.code_only


@pytest.mark.parametrize("command, expected", [
    ("echo 'a b' \"c\" && ls", "echo 'xxx' \"x\" && ls"),
    ('echo "a\\"b" ; ls', 'echo "xxxx" ; ls'),
    ("echo it\\'s; ls", "echo it\\'s; ls"),
    ("ls # note\npwd", "ls xxxxxx\npwd"),
    ("echo a#b", "echo a#b"),
    ("cat <<'EOF'\nab\ncd\nEOF\nls", "cat <<'EOF'\nxx\nxx\nEOF\nls"),
    ("cat <<EOF >f\nab\nEOF\nls", "cat <<EOF >f\nxx\nEOF\nls"),
    ("cat <<-END\n\tab\n\tEND\nls", "cat <<-END\nxxx\n\tEND\nls"),
    ("cat <<A <<B\n1\nA\n2\nB\nls", "cat <<A <<B\nx\nA\nx\nB\nls"),
    ("cat <<EOF\nab\ncd", "cat <<EOF\nxx\nxx"),
    ("cat <<< word\nls", "cat <<< word\nls"),
    ("echo 'ab", "echo 'xx"),
    ("", None), ("'", None), ('"\\', None), ("#", None),
    ("cat <<E\n", None), ("a 'b\nc' d # e\n<<F\nf\nF", None),
])
def test_code_only(command, expected):
    result = code_only(command)
    if expected is None:
        assert len(result) == len(command)
    else:
        assert result == expected
