"""Find the definition of a selected test."""
import re

_STRING_OR_COMMENT = re.compile(
    r'"""(?:\\.|[^\\])*?"""'
    r"|'''(?:\\.|[^\\])*?'''"
    r"|/\*.*?\*/"
    r'|"(?:\\.|[^"\\\n])*"'
    r"|'(?:\\.|[^'\\\n])*'"
    r"|//[^\n]*"
    r'|#(?!!?\[|")[^\n]*',
    re.DOTALL,
)


def defines_selected_test(text: str, selector: str) -> bool:
    """True when `text` has, outside comments and quoted strings, a `def`, `fn`, `func` or `function` definition
    whose name, after an optional `test_`, starts with the literal `selector`."""
    code = _STRING_OR_COMMENT.sub(" ", text)
    return re.search(
        r"(?:\b(?:def|fn|func)\s+|(?<![\w$])function(?:\s+|\s*\*\s*))(?:test_)?" + re.escape(selector), code
    ) is not None
