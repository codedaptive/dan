from dan.hooks.words.outer_spans import outer_spans
from dan.hooks.words.substitution_scan import SubstitutionScan
from dan.hooks.words.substitution_spans import SUBSTITUTION
from dan.hooks.words.tokens import tokens


def left_words(line: str) -> list[str]:
    """The words of `line`, each expansion in which the shell reading it runs a substitution made SUBSTITUTION."""
    scan = SubstitutionScan(line)
    scan.code(nested=False)
    out, start = [], 0
    for begin, end in outer_spans(scan.steps, SubstitutionScan(scan.cmd)):
        out += scan.cmd[start:begin], SUBSTITUTION
        start = end
    return tokens("".join([*out, scan.cmd[start:]]))
