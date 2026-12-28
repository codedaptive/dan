import re

from dan.hooks.zone_guard.interpreter_literals import interpreter_literals

_PYTHON = re.compile(r"\b(?:system|popen|subprocess|exec\w*|spawn\w*|check_output|check_call)\b")
_NODE = re.compile(r"\b(?:exec\w*|spawn\w*|child_process)\b")
_PERL = re.compile(r"\b(?:system|exec|qx)\b")
_RUBY = re.compile(r"\b(?:system|exec|spawn|IO\.popen|Open3)\b|%x")


def interpreter_runner(cmd: str, text: str) -> bool:
    if cmd == "python":
        return bool(_PYTHON.search(text))
    if cmd == "node":
        return bool(_NODE.search(text))
    if cmd == "ruby":
        return bool(_RUBY.search(text))
    if cmd == "perl":
        return bool(_PERL.search(text)) or any(
            s.startswith(("|", "-|")) or s.endswith("|") for s in interpreter_literals(text)
        )
    return False
