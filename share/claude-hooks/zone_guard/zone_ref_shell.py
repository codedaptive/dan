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
# The shell's quoting characters, removed before a word is read as the shell hands it on: `refs/heads/"zone"/x` and
# `zo\ne/x` reach git as zone refs.
_QUOTING = re.compile(r"[\"'\\]")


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


def _variable_word(text):
    """The first word holding `$` or a backtick, quotes removed, in a command of the shell text `text` that may run
    git (_may_run_git); None when there is none. The shell fills such a word in, so the ref it names is unknown."""
    for segment in _SEPARATORS.split(text):
        word = next((w for w in _QUOTING.sub("", segment).split() if "$" in w or "`" in w), None)
        if word and _may_run_git(segment):
            return word
    return None


# The shell aliases whose line is being judged (NAME lower-cased): a line that runs git with an alias already here
# (`!git zz` inside zz) is not judged again, which would never end.
_JUDGING = set()


def zone_ref_shell(name, text, folder=None):
    """Refuses (deny) the shell alias `name` (git's `!` alias) when its text `text` (with the call-time arguments
    after it, when the caller has them) may run git (_may_run_git) and either names a zone ref once the shell's quotes
    and backslashes are removed, or holds a word the shell fills in (`$` or a backtick) in a command that may run git
    (`!git branch -D $Z`, `"$1"`): the hook cannot judge every git command a shell runs, so naming the ref, or a word
    that may be one, is enough. A text that cannot run git cannot move a ref (`!ls zone/docs` reads a path, `!echo
    $HOME` prints one), so its words are not judged (Orc #15041). Then, given `folder` (where git runs the alias), the
    line is judged as the shell runs it by the guard's own check_command, wrappers and nested git included
    (`!cat f | xargs git branch -D`); without one (zone_ref_move's check when an alias is set, which zone_ref_subcommand
    already judges with its folder) only the text is judged. Not seen: git run by a script file the text names
    (`!sh do.sh` with the ref inside the file)."""
    found = _ZONE_TEXT.search(_QUOTING.sub("", text))
    if found and _may_run_git(text.removeprefix("!")):
        deny(GIT_ROUTE + f"git alias `{name}` runs a shell command on `{found.group()}`: a lane may not move its "
             "zone ref (the guard's generated-write check reads the request's base from it)")
    word = _variable_word(text.removeprefix("!"))
    if word:
        deny(GIT_ROUTE + f"git alias `{name}` runs git in a shell command with `{word}`, which the shell fills in: "
             "the guard cannot read the ref it names, and a lane may not move its zone ref (the guard's "
             "generated-write check reads the request's base from it)")
    if folder is None or name.lower() in _JUDGING:
        return
    from zone_guard.check_command import check_command   # here, not at the top: check_command reaches this module
    _JUDGING.add(name.lower())
    try:
        check_command(text.removeprefix("!"), folder)
    finally:
        _JUDGING.discard(name.lower())
