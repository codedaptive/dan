import re

from dan.manifest.branch_lines import branch_lines
from dan.manifest.branch_lines_mismatch import branch_lines_mismatch
from dan.manifest.reader import loads
from dan.model.errors import ManifestError


_LINES_HEADER = re.compile(r"\[(\[)?\s*branches\s*\.\s*lines\s*\](?(1)\])")


def check_branches(text: str) -> None:
    if any(_LINES_HEADER.match(line.lstrip()) for line in text.splitlines()):
        raise ManifestError("branches.lines must be an inline array")
    m = loads(text)
    if "branches" not in m:
        return
    lines = branch_lines(m)
    reason = branch_lines_mismatch(m)
    if reason is not None:
        raise ManifestError(reason)
    if sum(line.candidate is not None for line in lines) > 2:
        raise ManifestError("branches.lines allows at most two candidates")
