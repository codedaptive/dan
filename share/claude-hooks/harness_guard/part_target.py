import os
import re
from string import Template

from archive_outputs import archive_outputs
from command_words import command_words
from git_folder import git_folder
from git_globals import git_globals
from harness_guard.config import HOME
from harness_guard.discovered_git_dir import discovered_git_dir
from harness_guard.in_harness import in_harness
from harness_guard.resolve import resolve
from part_folders import part_folders
from redirects import redirects
from segments import segments
from tar_targets import tar_targets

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


def part_target(words, folder, roots, exported, unknown=False):
    """The harness path one part of a Bash command writes to, or None. Its redirects come first: each file a redirect
    writes is checked against `folder`, the folder the part runs in (the session's cwd, or that of a `cd` before it, as
    part_folders follows them), whatever the part runs. Its VAR=value prefixes and wrappers are dropped
    (command_words); its variables are those, over `exported` (what an earlier assignment or `export` on the command
    line gave it, refusal.py). An `env -C D` runs the rest in D, and each line an `env -S`, a `sudo -s` or a runner
    strip_prefix reads (xargs, find -exec, flock, watch, ...) runs is judged as a command run there. D's variables are expanded from `exported`, else the hook's environment (_run_folder); a D
    still holding `$` is a folder the guard cannot know (`unknown`, passed on to every part of those lines, a cd in
    them included): any write the guard reads in the part, wherever it names, is refused, named by its path (the words
    of a codeteam tool or of make, both in _TOOLS, are never read as writes). A part that runs one
    of codeteam's own tools (say, watch, push-up, watch-agent, zone-tool...) is how a team uses the harness, not a
    change to it, so its arguments (the manifest path, a message's words) are never read as writes. Any other part is
    judged by its plain words, its words apart from its redirects; a stdout write redirect (`>`, `1>`, `>>`, `&>`,
    `&>>`, `>|`, glued to its file or standing alone) makes the whole part a write, while one on another descriptor
    (`2>/dev/null`) or a descriptor move (`>&2`) does not. A write runs in `folder`, or a git `-C <dir>` in its place;
    a tar extracting writes in its -C folders (tar_targets). git is judged by its own outputs alone, so a redirect
    never makes its words or folder write targets: a `git archive` writes the file its -o/--output names, resolved
    against where it runs, and a git write (commit, add, push...) lands in the folder it runs in and in the trees
    git_globals finds (--git-dir, --work-tree, GIT_DIR, GIT_WORK_TREE, core.worktree); one whose
    `--config-env=core.worktree=VAR` names a variable it is not given is refused as that word, its worktree being
    unknown. The program a part runs is not what it writes either: `~/.local/bin/uv pip install --python
    <venv>/bin/python` writes into the venv (aimodel #4644)."""
    plain, targets = redirects(words)
    envs, plain, cwd, lines = command_words(plain)
    here, blind = _run_folder(cwd, folder, exported, unknown)
    envs = {**exported, **envs}
    return (next((t for t in targets if _lands(resolve(t, folder), roots, unknown)), None)
            or _line_target(lines, here, roots, envs, blind)
            or _plain_target(plain, words, here, roots, envs, blind))


def _run_folder(cwd, folder, exported, unknown):
    """The folder a part runs in and whether the guard cannot know it: `folder`, or its env -C / sudo -D folder `cwd`
    resolved against it. cwd's $NAME and ${NAME} are expanded from the names `exported` sets, else the hook's
    environment; the part's own VAR=value prefixes are not used, since the shell expands a command's words before
    they apply. The folder is unknown when the part runs inside an `unknown` one, or when the expanded word still
    holds `$`, judged before resolving it, since `$X/..` would normalise the unknown part away."""
    if cwd is None:
        return folder, unknown
    cwd = Template(cwd).safe_substitute({**os.environ, **exported})
    return resolve(cwd, folder), unknown or "$" in cwd


def _lands(path, roots, unknown):
    """Whether a write to the resolved `path` is refused: it is in the harness, or the part writing it runs in an
    `unknown` folder, where no write can be placed."""
    return in_harness(path, roots) or unknown


def _line_target(lines, folder, roots, envs, unknown):
    """The harness path the first of `lines` to write there names, each judged as a command run in `folder`, its parts
    in the folders its cds move them to, given the variables `envs`."""
    return next((t for line in lines for _, words, where in part_folders(segments(line), folder, str(HOME), resolve)
                 if (t := part_target(words, where, roots, envs, unknown))), None)


def _plain_target(plain, words, folder, roots, envs, unknown):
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
    named += _written(plain, where, redirected or wrote, trees)
    return next((p for p in named if _lands(resolve(p, where), roots, unknown)), None)


def _stdout_write(word):
    """Whether `word` is a redirect that writes stdout to a file, glued to it or standing alone: an operator on fd 1
    (written bare, as `1`, or led by `&`) that redirects() reads as writing its operand; `>&2` moves a descriptor."""
    return (word[:1] == ">" or word[:2] in ("1>", "&>")) and bool(redirects([word, "file"])[1])


def _written(plain, where, lands_here, trees):
    """The words a part writes to, in the order a refusal should name them; [] when it writes nothing. A part writes
    when `lands_here` (a stdout write redirect in a part that is not git, or a git write) or when _WRITES matches its
    plain words. Then its absolute or `~` paths and its relative words that are not options (resolved against
    `where`) are its targets. The folder it runs in is one too when the write lands there whatever the arguments: a
    redirected part, whose program may write anywhere it runs (unzip, curl -o), a git write, or an `ln` given one
    target, which links into it. A git write's `trees` (_git_writes) are targets as well, since git writes in them."""
    writes = list(_WRITES.finditer(" ".join(plain)))
    if not (writes or lands_here):
        return []
    args = [w for w in plain[1:] if not w.startswith("-")]
    here = [where] if lands_here or _one_target_ln(writes, args) else []
    return [m.group(1) for m in _PATHS.finditer(" ".join(plain[1:]))] + here + trees + args


def _one_target_ln(writes, args):
    """Whether the write verbs `writes` hold an `ln` given the one non-option word in `args`, which links into the
    folder it runs in."""
    return any(m["ln"] and len(args) == 1 for m in writes)


def _git_writes(plain, where, envs):
    """Whether `plain` holds a git write (a word whose basename is `git` followed by global options and a subcommand
    in _GIT_WRITES), the trees of its writes (git_globals, given the part's variables `envs`), and the --config-env
    words of those writes whose core.worktree cannot be known, which refuse the write whatever its folder. A relative
    core.worktree given with no git directory is joined onto the one git discovers from `where`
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
