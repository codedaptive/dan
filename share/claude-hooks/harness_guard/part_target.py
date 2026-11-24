import os
import re
from collections import ChainMap

from archive_outputs import archive_outputs
from brace_words import brace_words
from command_words import command_words
from git_folder import git_folder
from git_globals import git_globals
from harness_guard.config import HOME
from harness_guard.discovered_git_dir import discovered_git_dir
from harness_guard.in_harness import in_harness
from harness_guard.prefix_readings import prefix_readings
from harness_guard.resolve import resolve
from part_folders import part_folders
from redirects import redirects
from segments import segments
from shell_value import shell_value
from tar_targets import tar_targets

# A write verb at the start of a word. Redirects are not among them: redirects() reads a word that starts with a
# redirect operator (after an optional fd number or `&`); a `>` later in a word is not read as a redirect.
_WRITES = re.compile(r"(?<![^\s;&|(])(?:(?P<ln>ln)|tee|cp|mv|rm|rmdir|install|touch|mkdir|chmod|truncate|"
                     r"sudoedit|sed\s+(?:-[a-zA-Z]*\s+)*-i|perl\s+-[a-z]*i)(?=\s|$)")
# The git subcommands that write in the repository git runs on.
_GIT_WRITES = {"commit", "add", "push", "checkout", "reset", "restore", "rm", "mv", "merge", "rebase", "stash", "apply",
               "am", "cherry-pick", "switch", "branch", "tag", "worktree"}
_PATHS = re.compile(r"""(?:^|[\s='"(>])((?:~|/)[^\s'";|&<>()]+)""")
_TOOLS = {"codeteam", "codeteam2", "codeteam-land", "watch-agent", "zone-tool", "codeteam-slot", "codeteam-statusline",
         "make", "cd"}


def part_target(words, folder, roots, exported):
    """The harness path one part of a Bash command writes to, or None, as harness-guard.py's header says. Its words
    are expanded first from `exported` (what earlier assignments and `export`s set, refusal.py) over the hook's
    environment, once for each way bash and zsh read its VAR=value prefixes (prefix_readings, its braces expanded
    too), and it is refused if either reading writes in the harness. Each file a redirect writes is checked against
    `folder`, where the part runs (as part_folders follows the cds), whatever it runs; then each line an `env -S` or `sudo -s` hands on, run in the
    part's folder (_run_folder: its env -C or sudo -D folder, if any); then the program's own writes (_plain_target),
    its variables being its VAR=value prefixes over `exported`. A redirect's file, a write verb's word, a tar's folder
    or a git archive's output that cannot be known (_unknown) refuses the write, and in a folder the guard cannot
    know every write it reads is refused. The words of a codeteam tool or of make (_TOOLS) are how a team uses the
    harness, never writes. A stdout write redirect makes a part other than git's a write; git is judged by its own
    outputs: a `git archive`'s -o/--output file, and for a git write (commit, add, push...) the folder it runs in (its
    -C, git_folder) and the trees git_globals finds, one that cannot be known refusing the write as that word. The
    program a part runs is not what it writes: `uv pip install --python <venv>/bin/python` writes into the venv
    (aimodel #4644)."""
    variables = ChainMap(exported, os.environ)
    return next((t for expanded in prefix_readings(words, variables)
                 if (t := _reading_target(expanded, words, folder, roots, exported))), None)


def _reading_target(expanded, words, folder, roots, exported):
    """The harness path the part `words` writes to read as `expanded` (one of prefix_readings), or None."""
    plain, targets = redirects(expanded)
    envs, plain, cwd, lines = command_words(plain)
    here = _run_folder(cwd, folder, ChainMap(exported, os.environ))
    envs = {**exported, **envs}
    return (next((t for t in targets if _unknown(t) or _lands(resolve(t, folder), roots, folder)), None)
            or _line_target(lines, here, roots, envs)
            or _plain_target(plain, words, here, roots, envs))


def _run_folder(cwd, folder, variables):
    """The folder a part runs in: `folder`, or its env -C / sudo -D folder `cwd` resolved against it, cwd expanded from
    `variables` (sudo -i gives `$HOME`), not the part's own prefixes. An unknown `folder` stays so, and a cwd
    shell_value cannot know is returned as written, before `$X/..` could be normalised to a known folder."""
    if cwd is None or shell_value(folder, {}) is None:
        return folder
    value = shell_value(cwd, variables)
    return cwd if value is None else resolve(value, folder)


def _unknown(word):
    """Whether the guard cannot know the expanded `word`: it still holds `$` or a backtick (shell_value), or braces
    with too many words to expand (brace_words), which prefix_readings keeps as written."""
    return shell_value(word, {}) is None or brace_words(word) is None


def _lands(path, roots, folder):
    """Whether a write to the resolved `path` is refused: it is in the harness, or made in a `folder` that cannot be
    known (shell_value), where no write can be placed."""
    return in_harness(path, roots) or shell_value(folder, {}) is None


def _line_target(lines, folder, roots, envs):
    """The harness path the first of `lines` to write there names, each judged as a command run in `folder`, its parts
    in the folders its cds move them to, given the variables `envs` over the hook's environment."""
    variables = ChainMap(envs, os.environ)
    parts = (p for line in lines for p in part_folders(segments(line), folder, str(HOME), resolve, variables))
    return next((t for _, words, where in parts if (t := part_target(words, where, roots, envs))), None)


def _plain_target(plain, words, folder, roots, envs):
    """The harness path the program a part runs writes to, from its plain words `plain` (its `words` read for a
    stdout redirect), or None."""
    if not plain or os.path.basename(plain[0]) in _TOOLS:
        return None
    where = git_folder(plain, folder, resolve)
    wrote, trees, blind = _git_writes(plain, where, envs)
    if blind:
        return blind[0]
    redirected = os.path.basename(plain[0]) != "git" and any(map(_stdout_write, words))
    named = archive_outputs(plain) + tar_targets(plain, where, resolve)
    written, verb = _written(plain, where, redirected or wrote, trees)
    return (next((p for p in named + (written if verb else []) if _unknown(p)), None)
            or next((p for p in named + written if _lands(resolve(p, where), roots, where)), None))


def _stdout_write(word):
    """Whether `word` is a redirect that writes stdout to a file, glued to it or standing alone: an operator on fd 1
    (written bare, as `1`, or led by `&`) that redirects() reads as writing its operand; `>&2` moves a descriptor."""
    return (word[:1] == ">" or word[:2] in ("1>", "&>")) and bool(redirects([word, "file"])[1])


def _written(plain, where, lands_here, trees):
    """The words a part writes to, in the order a refusal should name them, and whether a write verb (_WRITES) names
    them, so that one of them that cannot be known refuses the write; ([], False) when it writes nothing. A part
    writes when `lands_here` (a stdout write redirect in a part that is not git, or a git write) or when _WRITES
    matches its plain words. Then its absolute or `~` paths and its relative words that are not options (resolved
    against `where`) are its targets. The folder it runs in is one too when the write lands there whatever the
    arguments: a redirected part, whose program may write anywhere it runs (unzip, curl -o), a git write, or an `ln`
    given one target, which links into it. A git write's `trees` (_git_writes) are targets as well, since git writes
    in them. Without a write verb the words are placed but not refused for being unknown: a git commit's message
    or an echo's text is no file."""
    writes = list(_WRITES.finditer(" ".join(plain)))
    if not (writes or lands_here):
        return [], False
    args = [w for w in plain[1:] if not w.startswith("-")]
    here = [where] if lands_here or any(m["ln"] and len(args) == 1 for m in writes) else []
    return [m.group(1) for m in _PATHS.finditer(" ".join(plain[1:]))] + here + trees + args, bool(writes)


def _git_writes(plain, where, envs):
    """Whether `plain` holds a git write (a word whose basename is `git` followed by global options and a subcommand
    in _GIT_WRITES), the trees of its writes (git_globals, given the part's variables `envs`), and the words of those
    writes git_globals cannot know (a tree, or a --config-env core.worktree), which refuse it whatever its folder. A
    relative core.worktree given with no git directory is joined onto the one git discovers from `where`
    (discovered_git_dir)."""
    wrote, trees, blind = False, [], []
    for start in (i for i, word in enumerate(plain) if os.path.basename(word) == "git"):
        rest = plain[start:]
        _, found, verb, loose, unknown = git_globals(rest, envs)
        if verb < len(rest) and rest[verb] in _GIT_WRITES:
            base = discovered_git_dir(resolve(".", where)) if loose else ""
            wrote = True
            trees += found + [os.path.join(base, path) for path in loose]
            blind += unknown
    return wrote, trees, blind
