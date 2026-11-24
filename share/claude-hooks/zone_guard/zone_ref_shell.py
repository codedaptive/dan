import os
import re
import shlex

from zone_guard.config import GIT_ROUTE
from zone_guard.deny import deny

# A zone ref in a shell alias's text: `zone/` (any case) starting a word or a refspec part, after an optional
# refs/heads/ or heads/. The match runs to the end of the word (whitespace, a quote, a backtick or a shell operator
# ends it), so the refusal can name the ref.
_ZONE_TEXT = re.compile(r"(?<![\w/.-])(?:refs/heads/|heads/)?zone/[^\s'\"`;|&()<>]*", re.IGNORECASE)
# Where one shell command ends and the next begins: a separator, a pipe, a subshell or a brace group.
_SEPARATORS = re.compile(r"[;&|()\n{}]")


def _runs_git(segment):
    """True when the shell command `segment` runs git: one of its words is `git` or a path ending in /git."""
    try:
        words = shlex.split(segment)
    except ValueError:
        words = segment.split()
    return any(os.path.basename(word) == "git" for word in words)


def zone_ref_shell(name, text):
    """Refuses (deny) the shell alias `name` (git's `!` alias) when a command in its text `text` runs git and names a
    zone ref: the hook cannot judge that git command's words as it judges the alias's own, so naming one is enough.
    A command that does not run git cannot move a ref (`!ls zone/docs` reads a path), so its zone words are not
    judged (Orc #15041). Not seen: git run by a script or a variable the text names (`!sh do.sh`, `!$G ...`)."""
    for segment in _SEPARATORS.split(text.removeprefix("!")):
        found = _ZONE_TEXT.search(segment)
        if found and _runs_git(segment):
            deny(GIT_ROUTE + f"git alias `{name}` runs a shell command on `{found.group()}`: a lane may not move its "
                 "zone ref (the guard's generated-write check reads the request's base from it)")
