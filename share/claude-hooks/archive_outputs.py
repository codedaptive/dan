"""The files a `git archive` writes; harness_guard/part_target.py uses it."""
import os
import re
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from git_globals import git_globals

_OUTPUT = re.compile(r"-o(.+)|--output=(.*)")


def archive_outputs(words):
    """The files a `git archive` among `words` writes (`-o F`, `-oF`, `--output F`, `--output=F`); [] for any other
    command. git_globals skips git's global options to find the git verb."""
    if os.path.basename(words[0]) != "git":
        return []
    i = git_globals(words, {})[2]
    if words[i:i + 1] != ["archive"]:
        return []
    rest = words[i + 1:]
    outs = []
    for word, after in zip(rest, rest[1:] + [""]):
        m = _OUTPUT.fullmatch(word)
        outs.append(after if word in ("-o", "--output") else m and (m[1] or m[2]))
    return [o for o in outs if o]
