"""The jj wrapper's work: run the real jj with the team's jj environment, or refuse (SPEC v5.5 §11)."""

from collections.abc import Mapping, Sequence
import os
import sys

import codeteam_jj
from jj_env import jj_env
from team_jj_config import team_jj_config

# jj's global options that take a value: the word after one is that value, not the verb.
_VALUED = {"-R", "--repository", "--config", "--config-file", "--at-op", "--at-operation", "--color"}
_READS = "the reads are `ccwuji status`, `git diff` and `git log`"
_CCWUJI_FORM = {"commit": "`jj commit` is `ccwuji save`", "resolve": "`jj resolve` is `ccwuji resolve`",
                **dict.fromkeys(("status", "diff", "log", "show"), _READS)}
_EVERY_FORM = f"`jj commit` is `ccwuji save`, `jj resolve` is `ccwuji resolve`, and {_READS}"


def jj_wrapper_main(args: Sequence[str], environ: Mapping[str, str], *, me: str, jj=None, execve=None) -> int:
    """Replace this process with jj run on args, or return 2 after one line on stderr when it refuses,
    or 127 after one line when execve raises OSError.

    For a team whose history is "ccwuji" it runs nothing and refuses, naming the ccwuji form of args' verb, or every
    form when the verb has none. A history that cannot be read leaves the decision to the config lookup.
    me is the wrapper's own path: a jj that resolves to it would run the wrapper again through PATH, forever.
    The defaults are read at call time so a test can replace codeteam_jj.JJ or os.execve."""
    try:
        history = codeteam_jj.codeteam_jj_history(environ)
    except codeteam_jj.JjError:
        history = None
    if history == "ccwuji":
        return _refuse(f"this team's history is ccwuji: {_CCWUJI_FORM.get(_verb(args), _EVERY_FORM)}")
    jj = jj or codeteam_jj.JJ
    if os.path.realpath(jj) == os.path.realpath(me):
        return _refuse(f"{jj} is this wrapper")
    try:
        config = team_jj_config(environ)
    except codeteam_jj.JjError as error:
        return _refuse(str(error))
    try:
        (execve or os.execve)(jj, [jj, *args], jj_env(config, environ, codeteam_jj.CONFIG_HOME))
    except OSError as error:
        print(f"jj (codeteam wrapper): cannot run {jj}: {error}", file=sys.stderr)
        return 127
    return 0


def _verb(args: Sequence[str]) -> str | None:
    """The first word of args that is neither an option nor the value of one in _VALUED."""
    words = iter(args)
    for word in words:
        if word in _VALUED:
            next(words, None)
        elif not word.startswith("-"):
            return word
    return None


def _refuse(reason: str) -> int:
    print(f"jj (codeteam wrapper): {reason}; jj not run", file=sys.stderr)
    return 2
