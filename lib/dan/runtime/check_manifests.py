from __future__ import annotations

import re
from pathlib import Path

from dan.manifest import reader
from dan.manifest.branch_lines import branch_lines
from dan.manifest.branch_lines_mismatch import branch_lines_mismatch
from dan.model.errors import FileError, JjError, ManifestError, TextError
from dan.paths.program_name import program_name
from dan.ports.session import ManifestPorts
from dan.runtime.owns_overlaps import owns_overlaps


def main(ports: ManifestPorts, argv):
    teams = Path(argv[0]) if argv else ports.here.parent / "teams"
    manifests = sorted(ports.files.glob(teams, '*.toml'))
    bad = []
    overlaps = []
    for m in manifests:
        if problem := _check(ports, m, overlaps):
            bad.append(problem)
    for line in bad:
        print(f"FAIL {line}", file=ports.stdout())
    for line in overlaps:
        print(line, file=ports.stdout())
    print(f"manifests: {len(manifests) - len(bad)} load, {len(bad)} do not", file=ports.stdout())
    return 1 if bad else 0


def _failure(m: Path, what: str, e: Exception | SystemExit) -> str:
    if isinstance(e, SystemExit):
        return f"{m.name} ({what}): {e}"
    cause = e.__cause__ if isinstance(e, (FileError, TextError)) else None
    return f"{m.name} ({what}): {type(cause or e).__name__}: {e}"


def _check(ports: ManifestPorts, m: Path, overlaps: list[str]) -> str | None:
    try:
        text = ports.files.read_text(m)
        manifest = reader.loads(text)
    except (SystemExit, Exception) as e:
        return _failure(m, "TOML", e)

    try:
        overlaps.extend(owns_overlaps(m.name, manifest, text))
    except Exception as e:
        overlaps.append(f"WARNING {m.name} (overlap scan): {type(e).__name__}: {e}")

    what = "branches"
    try:
        _branches(text)
        what = "history"
        if problem := ports.history_problem(m):
            raise JjError(problem)
        what = program_name("codeteam")
        ports.session_team(str(m))
        what = program_name("codeteam-land")
        ports.landing_team(str(m), create=False)
    except (SystemExit, Exception) as e:
        return _failure(m, what, e)
    return None


def _branches(text: str) -> None:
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
    product = str(m.get("product", ""))
    if product == "dan" or product.startswith("dan-"):
        return
    for name in (n for line in lines for n in (line.develop, line.candidate) if n):
        if re.fullmatch(r"(develop|candidate)-\d+\.x", name):
            raise ManifestError(f"major-only branch name {name!r} is allowed only for Dan")
