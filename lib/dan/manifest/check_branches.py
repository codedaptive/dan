import re
import tomllib

from dan.manifest.branch_lines import branch_lines
from dan.manifest.branch_lines_mismatch import branch_lines_mismatch
from dan.manifest.reader import loads
from dan.model.errors import ManifestError


_HEADER = re.compile(r"""\[(\[)?((?:[^\]"']|"(?:[^"\\]|\\.)*"|'[^']*')+)\](?(1)\])\s*(?:#.*)?""")


def _names_lines(line: str) -> bool:
    header = _HEADER.fullmatch(line.strip())
    if header is None:
        return False
    try:
        return tomllib.loads(f"{header.group(2)} = 0") == {"branches": {"lines": 0}}
    except tomllib.TOMLDecodeError:
        return False


def check_branches(text: str) -> None:
    if any(_names_lines(line) for line in text.splitlines()):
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
