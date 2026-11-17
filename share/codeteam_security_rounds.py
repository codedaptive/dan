"""Which started feature rounds Perkins reviews after landing (rule 12, Bob 2026-11-17; D561, creator #4660).

"Perkins's pre-landing review: move it after landing, as you recommend. Rule 12 means nothing waits on a security
review before landing; his review runs on the landed diff, and a finding is a fix-forward." So Stage 3 is the guard
alone, and Perkins reviews in the feature rounds after landing: a round is his when one of its landed work orders
changed a file matching `[land].security_paths`. With no list he reviews nothing (R-25), and a round with no such file
never names him.
"""

import fnmatch
from typing import Callable


def security_rounds(started: list, patterns: list[str], files_of: Callable[[str], list[str]]) -> list:
    """The (feature, round, todo) tuples of `started`, the same objects in the same order, that have a todo entry
    whose landed commit (entry["hash"]) changed a file matching one of the fnmatch `patterns`. `files_of(hash)` gives
    a commit's changed files; an entry with no hash (nothing landed) is not looked up."""
    if not patterns:
        return []
    return [item for item in started
            if any(entry["hash"] is not None and _matches(files_of(entry["hash"]), patterns) for entry in item[2])]


def _matches(files: list[str], patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(file, pattern) for file in files for pattern in patterns)
