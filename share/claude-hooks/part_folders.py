"""The folder each part of a compound shell command runs in, following its `cd`s; harness_guard/refusal.py and
harness_guard/part_target.py use it."""
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from brace_words import brace_words
from command_words import command_words
from redirects import redirects
from shell_value import shell_value

_PIPES = {"|", "|&"}
_LIST_ENDS = {";", "&"}
# The words that may come before a cd it follows, each running it in the shell itself: `command`, `time`, `builtin`,
# zsh's precommand modifiers `noglob` and `nocorrect`, and `!`, which negates the cd's status.
_IN_SHELL = {"command", "time", "builtin", "noglob", "nocorrect", "!"}


def part_folders(parts, cwd, home, resolve, variables):
    """Each (seg, words, sep) of `parts`, `sep` the separator after the part, as (seg, words, folder): the folder it
    runs in, from `cwd`. A cd is taken to run and succeed, so it moves the parts after it, except:
    - a cd in a pipeline (`|` or `|&` before or after it) runs in a subshell and moves nothing;
    - after a part ending in `&` the folder goes back to where its and-or list (the parts since the last `;` or `&`)
      started, since bash runs that list in the background;
    - after `cd X ||`, the parts joined by `||`, `|` or `|&` (a pipeline binds tighter than `||`) up to the first part
      ending otherwise run only if the cd failed: they are judged in the folder before the cd, a cd among them moves
      nothing, and the parts after them run in X. After a negated `! cd X` the same holds of `&&` in place of `||`,
      since its status is the cd's turned over.
    A cd's dirs are its words apart from options and redirects (`2>&1`, `> /dev/null`). Its folder: `home` with no dir;
    unchanged for `cd -` (OLDPWD is not tracked); else its one dir, first replaced by the one word its braces expand
    to (brace_words), its $NAME and ${NAME} then expanded from the mapping `variables` (shell_value; read as each cd
    is reached, so names the caller adds while judging earlier parts count), resolved against the folder the cd ran
    in with the caller's `resolve(path, cwd)`. A dir shell_value cannot know, or dirs that make more than one word,
    written so or by their braces (bash refuses such a cd, zsh reads two as a substitution in the folder's name, and
    the guard can place neither), give a folder that cannot be known, carried as written: the one dir (it holds `$`,
    a backtick or braces that expand), or several as one brace group `{d1,d2}` (_several). A relative cd from such a
    folder leaves it so, and only a cd to an absolute or `~` dir, or home, leaves it."""
    # held: X of a `cd X ||` while the parts that run only if it failed are judged; failed: the operator after the
    # cd whose parts run only if it failed (`||`, or `&&` after a negated cd)
    folder, start, before, held, failed = cwd, cwd, ";", None, "||"
    for seg, words, sep in parts:
        if before in _LIST_ENDS:
            start = folder
        yield seg, words, folder
        if held is not None:
            folder, held = (folder, held) if sep == failed or sep in _PIPES else (held, None)
        elif before not in _PIPES and sep not in _PIPES and \
                (cd := _cd_folder(words, folder, home, resolve, variables)) is not None:
            new, failed = cd
            folder, held = (folder, new) if sep == failed else (new, None)
        if sep == "&":
            folder = start
        before = sep


def _cd_folder(words, folder, home, resolve, variables):
    """The folder a `cd` part goes to from `folder` and the operator after it whose parts run only if the cd failed
    (`&&` when an odd number of `!` negate it, else `||`), or None when the part is not a cd. Only assignments,
    _IN_SHELL's words and their options may come before it; a cd behind any other wrapper is not followed (`env cd X`
    and `nohup cd X` run cd as a program in a child process, which moves nothing). strip_prefix leaves `builtin` in
    place, so it is dropped here."""
    plain = redirects(words)[0]
    args = command_words(plain)[1]
    if args[:1] == ["builtin"]:
        args = args[1:]
    prefix = plain[:len(plain) - len(args)]
    if args[:1] != ["cd"] or not all("=" in w or w in _IN_SHELL or w.startswith("-") for w in prefix):
        return None
    failed = "&&" if prefix.count("!") % 2 else "||"
    dirs = [a for a in args[1:] if a == "-" or not a.startswith("-")]
    if not dirs:
        return home, failed
    if len(dirs) > 1:
        return _several(dirs), failed
    return (folder if dirs[0] == "-" else _moved(dirs[0], folder, resolve, variables)), failed


def _several(dirs):
    """The folder a cd given the several `dirs` is carried as, one _known never knows: `{d1,d2}`, led by a backtick
    when a dir's own unpaired `}` keeps that group from expanding."""
    group = "{" + ",".join(dirs) + "}"
    return "`" + group if _known(group) else group


def _moved(word, folder, resolve, variables):
    """The folder a cd to `word` goes to from `folder`, as part_folders' docstring says."""
    words = brace_words(word) or []
    value = shell_value(words[0], variables) if len(words) == 1 else None
    if value is None:
        return word
    if value.startswith(("/", "~")) or _known(folder):
        return resolve(value, folder)
    return folder


def _known(folder):
    """Whether the guard can know `folder`: it holds no `$` or backtick, and no braces that expand (the dirs of a cd
    carried as written)."""
    return shell_value(folder, {}) is not None and brace_words(folder) == [folder]
