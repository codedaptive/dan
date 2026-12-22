import re

from dan.manifest import reader
from dan.manifest.branch_lines import branch_lines
from dan.manifest.branch_lines_mismatch import branch_lines_mismatch
from dan.model.errors import ManifestError


def _check_names(develop: str, candidate: str | None) -> None:
    for name in (develop, candidate):
        if name and re.fullmatch(r"(develop|candidate)-\d+\.x", name):
            raise ManifestError(f"major-only branch name {name!r} is allowed only for Dan")


def check_branches(text: str) -> None:
    m = reader.loads(text)
    if "branches" not in m:
        return
    if re.search(r"^[ \t]*\[{1,2}[ \t]*branches[ \t]*\.[ \t]*lines[ \t]*\]{1,2}", text, re.MULTILINE):
        raise ManifestError("branches.lines must be an inline array")
    lines = branch_lines(m)
    if reason := branch_lines_mismatch(m):
        raise ManifestError(reason)
    if sum(line.candidate is not None for line in lines) > 2:
        raise ManifestError("branches.lines allows at most two candidates")
    product = m.get("product", "")
    if product == "dan" or product.startswith("dan-"):
        return
    for line in lines:
        _check_names(line.develop, line.candidate)
