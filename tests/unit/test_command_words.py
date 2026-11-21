import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("command_words", ROOT / "share" / "claude-hooks" / "command_words.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
command_words = module.command_words


@pytest.mark.parametrize("words, expected", [
    (["VAR=x", "OTHER=y", "git", "A=b"], ["git", "A=b"]),
    (["VAR=x", "/bin/a=b", "arg"], ["/bin/a=b", "arg"]),
    (["VAR=x", "~/a=b", "arg"], ["~/a=b", "arg"]),
    (["VAR=x", "./a=b", "arg"], ["./a=b", "arg"]),
    (["A=1", "B=2"], []),
    ([], []),
])
def test_command_words(words, expected):
    assert command_words(words) == expected
