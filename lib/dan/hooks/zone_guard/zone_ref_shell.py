import re
import shlex

from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.paths.program_name import program_name

# A zone ref in a shell alias's text once QUOTING is removed from it: `zone/` (any case) starting a word or a refspec
# part, after an optional refs/heads/ or heads/. The match runs to the end of the word (whitespace, a backtick or a
# shell operator ends it), so the refusal can name the ref.
_ZONE_TEXT = re.compile(r"(?<![\w/.-])(?:refs/heads/|heads/)?zone/[^\s'\"`;|&()<>]*", re.IGNORECASE)
# `git` as a word anywhere in the raw text, quoted or not: `sh -c 'git ...'`, `$(which git)`, `/usr/bin/git`, `G=git`.
_GIT_WORD = re.compile(r"(?<![\w.-])git(?![\w.-])")
# Where one shell command ends and the next begins: a separator, a pipe, a subshell or a brace group. A group's `{`
# and `}` are words of their own; one inside a word is brace expansion (`{z,}one/x`), which _variable_word reads.
SEPARATORS = re.compile(r"[;&|()\n]|(?<!\S)[{}](?!\S)")
# Command words that run another command the text may not show as `git`.
_WRAPPERS = {"sh", "bash", "zsh", "dash", "ksh", "eval", "env", "exec", "command", "xargs", "nohup", "time", "sudo"}
# The shell's quoting characters, removed before a word is read as the shell hands it on: `refs/heads/"zone"/x` and
# `zo\ne/x` reach git as zone refs.
QUOTING = re.compile(r"[\"'\\]")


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
    rewrites (shell_rewrites: `$G`, `/usr/bin/gi[t]`, `=git`), whose command the hook cannot see."""
    if _GIT_WORD.search(text):
        return True
    for segment in SEPARATORS.split(text):
        command = _command_word(segment)   # unquoted, so `"gi"t` and `g\it` read as git
        word = command.rsplit("/", 1)[-1]
        if word == "git" or word in _WRAPPERS or shell_rewrites(command):
            return True
    return False


def _variable_word(text):
    """The first word the shell rewrites (shell_rewrites: `$Z`, `{z,}one/x`, `zone/*`), quotes removed, in a command
    of the shell text `text` that may run git (_may_run_git); None when there is none. The shell fills such a word
    in, so the ref it names is unknown."""
    for segment in SEPARATORS.split(text):
        word = next((w for w in QUOTING.sub("", segment).split() if shell_rewrites(w)), None)
        if word and _may_run_git(segment):
            return word
    return None


# The shell aliases whose line is being judged (NAME lower-cased): a line that runs git with an alias already here
# (`!git zz` inside zz) is not judged again, which would never end.
_JUDGING = set()


def zone_ref_shell(ctx, name, text, folder):
    """Refuses (deny) the shell alias `name` (git's `!` alias) when its text `text` (with the call-time arguments
    after it, when the caller has them) may run git (_may_run_git) and either names a zone ref once the shell's quotes
    and backslashes are removed, or holds a word the shell rewrites (shell_rewrites) in a command that may run it
    (`!git branch -D $Z`, `"$1"`, `{z,}one/x`): the hook cannot judge every git command a shell runs, so naming the ref, or a word
    that may be one, is enough. A text that cannot run git cannot move a ref (`!ls zone/docs` reads a path, `!echo
    $HOME` prints one), so its words are not judged (Orc #15041). Then the line is judged as the shell runs it at
    `folder` (where git runs the alias) by the guard's own check_command, wrappers and nested git included
    (`!cat f | xargs git branch -D`). Not seen: git run by a script file the text names
    (`!sh do.sh` with the ref inside the file)."""
    found = _ZONE_TEXT.search(QUOTING.sub("", text))
    if found and _may_run_git(text.removeprefix("!")):
        deny(GIT_ROUTE + f"git alias `{name}` runs a shell command on `{found.group()}`: a lane may not move its "
             "zone ref (the guard's generated-write check reads the request's base from it); move your work with "
             f"{program_name('codeteam-land')} join")
    word = _variable_word(text.removeprefix("!"))
    if word:
        deny(GIT_ROUTE + f"git alias `{name}` runs git in a shell command with `{word}`, which the shell rewrites: "
             "the guard cannot read the ref it names, and a lane may not move its zone ref (the guard's "
             "generated-write check reads the request's base from it); "
             "run the git commands the alias stands for by name")
    if name.lower() in _JUDGING:
        return
    check_command = ctx.check_command
    _JUDGING.add(name.lower())
    try:
        check_command(ctx, text.removeprefix("!"), folder)
    finally:
        _JUDGING.discard(name.lower())
