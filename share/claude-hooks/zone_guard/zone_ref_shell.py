import re
import shlex

from zone_guard.config import GIT_ROUTE
from zone_guard.deny import deny

# A zone ref in a shell alias's text: `zone/` (any case) starting a word or a refspec part, after an optional
# refs/heads/ or heads/. The match runs to the end of the word (whitespace, a quote, a backtick or a shell operator
# ends it), so the refusal can name the ref.
_ZONE_TEXT = re.compile(r"(?<![\w/.-])(?:refs/heads/|heads/)?zone/[^\s'\"`;|&()<>]*", re.IGNORECASE)
# `git` as a word anywhere in the raw text, quoted or not: `sh -c 'git ...'`, `$(which git)`, `/usr/bin/git`, `G=git`.
_GIT_WORD = re.compile(r"(?<![\w.-])git(?![\w.-])")
# Where one shell command ends and the next begins: a separator, a pipe, a subshell or a brace group.
_SEPARATORS = re.compile(r"[;&|()\n{}]")
# Command words that run another command the text may not show as `git`.
_WRAPPERS = {"sh", "bash", "zsh", "dash", "ksh", "eval", "env", "exec", "command", "xargs", "nohup", "time", "sudo"}


def _command_word(segment):
    """The command word of the shell command `segment`, past any VAR=value assignments; "" when there is none."""
    try:
        words = shlex.split(segment)
    except ValueError:
        words = segment.split()
    words = [w for w in words if not re.fullmatch(r"[A-Za-z_]\w*=.*", w)]
    return words[0] if words else ""


def _may_run_git(text):
    """True when the shell text `text` may run git: `git` is a word in it, a command word is git once the shell
    removes its quotes and backslashes, or a command in it is a shell or wrapper (_WRAPPERS) or a word the shell
    makes (starting with `$` or a backtick), whose command the hook cannot see."""
    if _GIT_WORD.search(text):
        return True
    for segment in _SEPARATORS.split(text):
        word = _command_word(segment).rsplit("/", 1)[-1]   # unquoted, so `"gi"t` and `g\it` read as git
        if word == "git" or word in _WRAPPERS or word.startswith(("$", "`")):
            return True
    return False


def zone_ref_shell(name, text):
    """Refuses (deny) the shell alias `name` (git's `!` alias) when its text `text` names a zone ref and may run git
    (_may_run_git): the hook cannot judge the git command a shell runs, so naming the ref is enough. A text that
    cannot run git cannot move a ref (`!ls zone/docs` reads a path), so its zone words are not judged (Orc #15041).
    Not seen: git run by a script file the text names (`!sh do.sh` with the ref inside the file), and a ref the text
    names through a variable or a backtick (`!git branch -D $Z`): neither is judged here."""
    found = _ZONE_TEXT.search(text)
    if found and _may_run_git(text.removeprefix("!")):
        deny(GIT_ROUTE + f"git alias `{name}` runs a shell command on `{found.group()}`: a lane may not move its "
             "zone ref (the guard's generated-write check reads the request's base from it)")
