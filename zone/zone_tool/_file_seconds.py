"""The seconds each test file took in one zone-tool test run, read from the run's log."""
import os
import re
import shlex
from pathlib import Path

# One pytest --durations line (`0.01s call     pkg/test_a.py::test_a`): its seconds, phase and the nodeid's file part.
DURATION_LINE = re.compile(r"^\s*(\d+(?:\.\d+)?)s\s+(setup|call|teardown)\s+(\S.*?)::")
# The header pytest prints above its durations lines.
DURATIONS_HEADER = re.compile(r"^=+ slowest (?:\d+ )?durations =+$")
# test-one's line for each leg it starts (share/codeteam_run_planned.py), and the ok or FAIL line ending a leg.
LEG_LINE = "test-one: run "
LEG_END = re.compile(r"^(?:ok  |FAIL) (\S+) \((?:exit -?\d+, )?(\d+(?:\.\d+)?) s\)$")


def _pytest_words(words: list[str]) -> list[str] | None:
    """The words after `-m pytest`, or None for a leg that is not pytest."""
    index = next((i for i in range(len(words) - 1) if words[i:i + 2] == ["-m", "pytest"]), None)
    return None if index is None else words[index + 2:]


def _rootdir(words: list[str], root: Path) -> str:
    """A leg's rootdir as an absolute path: its last --rootdir word resolved against root (test-one's own --rootdir=.
    comes first, so a PYTEST_ARGS one wins, as in pytest), else root."""
    rootdir = "."
    for index, word in enumerate(words):
        if word.startswith("--rootdir="):
            rootdir = word.split("=", 1)[1]
        elif word == "--rootdir" and index + 1 < len(words):
            rootdir = words[index + 1]
    return os.path.normpath(root / rootdir)


def _file_seconds(lines: list[str], root: Path) -> dict[str, float]:
    """Seconds per test file, repo-relative, slowest first, rounded to 2 places: a pytest leg's durations lines summed
    per nodeid file (resolved against the leg's rootdir), and a script or .sh leg's own ok or FAIL line."""
    seconds: dict[str, float] = {}
    leg = None  # None before the first leg; then the pytest leg's rootdir, or "" for a script or .sh leg
    for line in lines:
        if line.startswith(LEG_LINE):
            words = _pytest_words(shlex.split(line[len(LEG_LINE):]))
            leg = "" if words is None else _rootdir(words, root)
        elif leg and (m := DURATION_LINE.match(line)):
            path = os.path.relpath(os.path.join(leg, m.group(3)), root)
            seconds[path] = seconds.get(path, 0.0) + float(m.group(1))
        elif leg == "" and (m := LEG_END.match(line)):
            path = os.path.normpath(m.group(1))
            seconds[path] = seconds.get(path, 0.0) + float(m.group(2))
    return dict(sorted(((p, round(s, 2)) for p, s in seconds.items()), key=lambda item: -item[1]))
