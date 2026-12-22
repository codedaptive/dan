import os
import shlex

from dan.hooks.words.segments import segments
from dan.hooks.words.strip_prefix import strip_prefix


def lone_line(line: str) -> bool:
    if not line or any(token in line for token in ("$(", "`", "<(", ">(")):
        return False
    try:
        shlex.split(line)
        count = 0
        for _, words, _ in segments(line):
            own, command = strip_prefix(words)
            if not command:
                return False
            if command[0] in ("cd", "pushd") or (command[:2] == ["git", "add"] and not own):
                continue
            if os.path.basename(command[0]) != "git":
                return False
            count += 1
        return count == 1
    except ValueError:
        return False
