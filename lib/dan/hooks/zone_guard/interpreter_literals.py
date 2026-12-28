import re

_LITERAL = re.compile(r""""((?:[^"\\]|\\.)*)"|'((?:[^'\\]|\\.)*)'""", re.DOTALL)


def interpreter_literals(text: str) -> list[str]:
    return [double or single for double, single in _LITERAL.findall(text)]
