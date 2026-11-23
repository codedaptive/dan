import os
import re

from archive_outputs import archive_outputs
from command_words import command_words
from git_folder import git_folder
from git_globals import git_globals
from harness_guard.config import HOME
from harness_guard.discovered_git_dir import discovered_git_dir
from harness_guard.in_harness import in_harness
from harness_guard.resolve import resolve
from harness_guard.tar_targets import tar_targets
from part_folders import part_folders
from redirects import redirects
from segments import segments

# A write verb at the start of a word. Redirects are not among them: redirects() reads a word that starts with a
# redirect operator (after an optional fd number or `&`); a `>` later in a word is not read as a redirect.
_WRITES = re.compile(r"(?<![^\s;&|(])(?:(?P<ln>ln)|tee|cp|mv|rm|rmdir|install|touch|mkdir|chmod|truncate|"
                     r"sed\s+(?:-[a-zA-Z]*\s+)*-i|perl\s+-[a-z]*i)(?=\s|$)")
# The git subcommands that write in the repository git runs on.
_GIT_WRITES = {"commit", "add", "push", "checkout", "reset", "restore", "rm", "mv", "merge", "rebase", "stash", "apply",
               "am", "cherry-pick", "switch", "branch", "tag", "worktree"}
_PATHS = re.compile(r"""(?:^|[\s='"(>])((?:~|/)[^\s'";|&<>()]+)""")


_TOOLS = {"codeteam", "codeteam2", "codeteam-land", "watch-agent", "zone-tool", "codeteam-slot", "codeteam-statusline",
         "make", "cd"}


def part_target(words, folder, roots):
    """The harness path one part of a Bash command writes to, or None. Its redirects come first: each file a redirect
    writes is checked against `folder`, the folder the part runs in (the session's cwd, or that of a `cd` before it,
    as part_folders follows them), whatever the part runs. Its VAR=value prefixes and wrappers are dropped
    (command_words): an `env -C D` runs the rest in D, and each line an `env -S` or `sudo -s` runs is judged as a
    command run there. A part that runs one of codeteam's own tools (say, watch, push-up, watch-agent, zone-tool...)
    is how a team uses the harness, not a change to it, so its arguments (the manifest path, a message's words) are
    never read as writes. Any other part is judged by its plain words, its words apart from its redirects; a stdout
    write redirect (`>`, `1>`, `>>`, `&>`, `&>>`, `>|`, glued to its file or standing alone) makes the whole part a
    write, while one on another descriptor (`2>/dev/null`) or a descriptor move (`>&2`) does not. A write runs in
    `folder`, or a git `-C <dir>` in its place; a tar extracting writes in its -C folders (tar_targets). git is
    judged by its own outputs alone, so a redirect never makes its words or folder write targets: a `git archive`
    writes the file its -o/--output names, resolved against where it runs, and a git write (commit, add, push...)
    lands in the folder it runs in and in the trees git_globals finds (--git-dir, --work-tree, GIT_DIR,
    GIT_WORK_TREE, core.worktree); one whose `--config-env=core.worktree=VAR` names a variable the part does not assign
    is refused as that word, its worktree being unknown. The program a part runs is not what it writes either:
    `~/.local/bin/uv pip install --python <venv>/bin/python` writes into the venv (aimodel #4644)."""
    plain, targets = redirects(words)
    hit = next((t for t in targets if in_harness(resolve(t, folder), roots)), None)
    envs, plain, cwd, lines = command_words(plain)
    folder = folder if cwd is None else resolve(cwd, folder)
    hit = hit or next((t for line in lines for _, line_words, line_folder
                       in part_folders(segments(line), folder, str(HOME), resolve)
                       if (t := part_target(line_words, line_folder, roots))), None)
    if hit or not plain or os.path.basename(plain[0]) in _TOOLS:
        return hit
    where = git_folder(plain, folder, resolve)
    redirected = os.path.basename(plain[0]) != "git" and any(map(_stdout_write, words))
    gits, blind = _git_writes(plain, where, envs)
    if blind:
        return blind[0]
    named = archive_outputs(plain) + tar_targets(plain, where) + _written(plain, where, redirected, gits)
    return next((p for p in named if in_harness(resolve(p, where), roots)), None)


def _stdout_write(word):
    """Whether `word` is a redirect that writes stdout to a file, glued to it or standing alone: an operator on fd 1
    (written bare, as `1`, or led by `&`) that redirects() reads as writing its operand; `>&2` moves a descriptor."""
    return (word[:1] == ">" or word[:2] in ("1>", "&>")) and bool(redirects([word, "file"])[1])


def _written(plain, where, redirected, gits):
    """The words a part writes to, in the order a refusal should name them; [] when it writes nothing. A part writes
    when it is `redirected` (a stdout write redirect in a part that is not git), when _WRITES matches its plain words,
    or when it holds a git write (`gits`, the trees of each, from _git_writes). Then its absolute or `~` paths and its
    relative words that are not options (resolved against `where`) are its targets. The folder it runs in is one too
    when the write lands there whatever the arguments: a redirected part, whose program may write anywhere it runs
    (unzip, curl -o), a git write, or an `ln` given one target, which links into it. A git write's trees are targets
    as well, since git writes in them."""
    writes = list(_WRITES.finditer(" ".join(plain)))
    if not (writes or gits or redirected):
        return []
    args = [w for w in plain[1:] if not w.startswith("-")]
    named = [m.group(1) for m in _PATHS.finditer(" ".join(plain[1:]))]
    if redirected or gits or any(m["ln"] and len(args) == 1 for m in writes):
        named.append(where)
    return named + [tree for trees in gits for tree in trees] + args


def _git_writes(plain, where, envs):
    """The trees (git_globals, given the part's assignments `envs`) of each git write among `plain`, one list per
    write, and the --config-env words of those writes whose core.worktree cannot be known, which refuse the write
    whatever its folder: a word whose basename is `git` followed by global options and a subcommand in _GIT_WRITES.
    A relative core.worktree given with no git directory is joined onto the one git discovers from `where`
    (discovered_git_dir). ([], []) when there is no git write."""
    writes, blind = [], []
    for start in (i for i, word in enumerate(plain) if os.path.basename(word) == "git"):
        rest = plain[start:]
        _, trees, verb, loose, unknown = git_globals(rest, envs)
        if verb < len(rest) and rest[verb] in _GIT_WRITES:
            base = discovered_git_dir(resolve(".", where)) if loose else ""
            writes.append(trees + [os.path.join(base, path) for path in loose])
            blind += unknown
    return writes, blind
