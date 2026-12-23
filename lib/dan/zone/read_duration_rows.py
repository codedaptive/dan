import os
import re
import shlex
from collections.abc import Iterator
from pathlib import Path

from dan.zone.read_duration_line import read_duration_line

LEG_LINE = "test-one: run "
LEG_END = re.compile(r"^(?:ok  |FAIL) (\S+) \((?:exit -?\d+, )?(\d+(?:\.\d+)?) s\)$")


def _pytest_words(words: list[str]) -> list[str] | None:
    index = next((i for i in range(len(words) - 1) if words[i:i + 2] == ["-m", "pytest"]), None)
    return None if index is None else words[index + 2:]


def _rootdir(words: list[str], root: Path) -> str:
    rootdir = "."
    for index, word in enumerate(words):
        if word.startswith("--rootdir="):
            rootdir = word.split("=", 1)[1]
        elif word == "--rootdir" and index + 1 < len(words):
            rootdir = words[index + 1]
    return os.path.normpath(root / rootdir)


def read_duration_rows(lines: list[str], root: Path) -> Iterator[tuple[str, str, float]]:
    leg = str(root)
    for line in lines:
        if line.startswith(LEG_LINE):
            words = _pytest_words(shlex.split(line[len(LEG_LINE):]))
            leg = "" if words is None else _rootdir(words, root)
        elif leg and (row := read_duration_line(line)):
            seconds, file_part, suffix = row
            yield os.path.relpath(os.path.join(leg, file_part), root), suffix, seconds
        elif not leg and (m := LEG_END.match(line)):
            yield os.path.normpath(m.group(1)), "", float(m.group(2))
