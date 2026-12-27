"""Vitest failures and file-level rows for outstanding findings."""
import re
from dan.model.strip_colour import lane_strip_colour


_SUMMARY = re.compile(r"^\s*FAIL\s+(?:\S+\s+)?(\S+\.[A-Za-z0-9]+)(?:( > .+)| \[ .* \])?$")


def vitest_failures(text: str) -> list[tuple[str, str | None]]:
    """(file, "<file> > ... > <test>") for each failing test and (file, None) for each failing file, in order of first
    appearance, once each."""
    pairs = []
    for line in text.split("\n"):
        if m := _SUMMARY.match(lane_strip_colour(line)):
            pairs.append((m[1], m[1] + m[2] if m[2] else None))
    return list(dict.fromkeys(pairs))


# The same cap as the run-wide failing list: a finding's text names at most this many tests.
_MOST = 20


def _failing_files(text: str) -> dict[str, list[str]]:
    """Each failing file vitest's summary in text names, in order, with its failing tests ([] for a file that failed
    as a whole)."""
    files: dict[str, list[str]] = {}
    for file, test in vitest_failures(text):
        files.setdefault(file, []).extend([test] if test is not None else [])
    return files


def file_test_rows(res: dict, open_names: list[str]) -> list[dict]:
    """One fail entry per failing file vitest's summary in res["tail"] names, in order, then a pass for each open name
    not among them (a hung run's open `suite` aside), then on a hung run the `suite` entry; [] for a run that passed
    or names no vitest failure."""
    if res["result"] not in ("fail", "hung"):
        return []
    files = _failing_files(res.get("tail", ""))
    if not files:
        return []
    tests = [{"name": file, "result": "fail", "seconds": None, "failing": names[:_MOST]}
             for file, names in files.items()]
    hung = res["result"] == "hung"
    tests.extend({"name": name, "result": "pass", "seconds": None} for name in open_names
                 if name not in files and not (hung and name == "suite"))
    if hung:
        tests.append({"name": "suite", "result": "hung", "seconds": res.get("seconds")})
    return tests
