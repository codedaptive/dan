"""share/claude-hooks/shell_loop.py and shell-loop-guard.py's decide (Bob's ruling on Q-rm-check, creator #4554,
2026-11-16): a Bash command holding a for, while or until loop is refused with rule 6's reason; a plain command, a
pipeline, `cd x && make` and a quoted `for` go through, and so does input the hook cannot read. Both functions are
loaded from their files and called directly; nothing runs a shell."""
import importlib.machinery
import importlib.util
import json
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[2] / "share" / "claude-hooks"


def load(name, path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
    return module


has_loop = load("shell_loop_under_test", HOOKS / "shell_loop.py").has_loop
decide = load("shell_loop_guard_under_test", HOOKS / "shell-loop-guard.py").decide


@pytest.mark.parametrize("cmd", [
    "for f in *.py; do wc -l $f; done",
    "while read l; do echo $l; done < list.txt",
    "until make; do sleep 1; done",
    "cd src && for f in a b; do echo $f; done",
    "ls | while read f; do echo $f; done",
    "echo start\nfor f in a b\ndo echo $f\ndone",
    "x=$(for f in a b; do echo $f; done)",
    "if true; then for f in a; do :; done; fi",
    "cat <<EOF | while read l; do echo $l; done\nbody\nEOF",
    "cd x && \\\nfor f in a; do :; done",
    "( until false; do :; done )",
    # A substitution inside double quotes still runs (codeteam-jj Kong, #4563).
    'echo "$(for f in a; do :; done)"',
    'echo "`while true; do :; done`"',
    'echo "x $(echo "$(until false; do :; done)")"',
    "{ for f in a; do :; done; }",
    "time for f in a; do :; done",
])
def test_a_loop_is_found(cmd):
    assert has_loop(cmd) is True


@pytest.mark.parametrize("cmd", [
    "ls -la",
    "git log --oneline | head -5",
    "cd x && make",
    "grep -n 'for i in' notes.txt",
    'git commit -m "for x in y; do z; done"',
    '"for" x',
    "\\for x",
    "echo for while until",
    "make test-for",
    "rg -n foo src  # loop for each file later",
    "cat <<'EOF' > notes.md\nfor each file\nwhile it runs\nEOF",
    "bash -c 'for f in a; do :; done'",
    "echo hi! for",
    "",
    # A keyword word that is an argument starts no command (codeteam-jj Kong, #4563).
    "echo do for x",
    "echo then for x",
    "echo time for",
    "git log --grep '{' for",
    'echo "$(echo for)"',
    "X=1 for",
])
def test_no_loop_is_found(cmd):
    assert has_loop(cmd) is False


def call(command, tool="Bash"):
    return json.dumps({"tool_name": tool, "tool_input": {"command": command}})


@pytest.mark.parametrize("raw, denied", [
    (call("for f in a b; do echo $f; done"), True),
    (call("cd x && make"), False),
    (call("for f in a; do :; done", tool="Read"), False),
    ("not json", False),
    ("", False),
    ("[]", False),
    (json.dumps({"tool_name": "Bash"}), False),
    (json.dumps({"tool_name": "Bash", "tool_input": {"command": 7}}), False),
])
def test_decide(raw, denied):
    output = decide(raw)
    if denied:
        hook_output = json.loads(output)["hookSpecificOutput"]
        assert hook_output["hookEventName"] == "PreToolUse"
        assert hook_output["permissionDecision"] == "deny"
        assert "Rule 6" in hook_output["permissionDecisionReason"]
    else:
        assert output == ""


def test_decide_allows_when_real_parser_exceeds_recursion_limit():
    command = 'echo "' + '$(' * 2000 + 'for f in a; do :; done' + ')' * 2000 + '"'
    assert decide(call(command)) == ""
