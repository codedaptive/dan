"""The files a `git archive` writes; harness_guard/part_target.py uses it."""
import os
import re

from dan.hooks.words.git_globals import git_globals

_OUTPUT = re.compile(r"-o(.+)|--output=(.*)", re.S)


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
