import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("command_words", ROOT / "share" / "claude-hooks" / "command_words.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
command_words = module.command_words


def test_assignment_prefixes_are_dropped_before_the_command():
    assert command_words(["VAR=x", "OTHER=y", "git", "A=b"]) == ["git", "A=b"]


def test_path_like_words_with_equals_are_kept():
    assert command_words(["VAR=x", "/bin/a=b", "arg"]) == ["/bin/a=b", "arg"]
    assert command_words(["VAR=x", "~/a=b", "arg"]) == ["~/a=b", "arg"]
    assert command_words(["VAR=x", "./a=b", "arg"]) == ["./a=b", "arg"]


def test_all_assignment_prefixes_leave_no_command():
    assert command_words(["A=1", "B=2"]) == []


def test_empty_words_leave_no_command():
    assert command_words([]) == []
