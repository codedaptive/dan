import os
import re

from command_words import command_words
from git_folder import git_folder
from git_globals import git_globals
from harness_guard.discovered_git_dir import discovered_git_dir
from harness_guard.in_harness import in_harness
from harness_guard.resolve import resolve
from redirects import redirects

# A write verb at the start of a word. Redirects are not among them: redirects() reads a word that starts with a
# redirect operator (after an optional fd number or `&`); a `>` later in a word is not read as a redirect.
_WRITES = re.compile(r"(?<![^\s;&|(])(?:(?P<ln>ln)|tee|cp|mv|rm|rmdir|install|touch|mkdir|chmod|truncate|"
                     r"sed\s+(?:-[a-zA-Z]*\s+)*-i|perl\s+-[a-z]*i)(?=\s|$)")
# The git subcommands that write in the repository git runs on.
_GIT_WRITES = {"commit", "add", "push", "checkout", "reset", "restore", "rm", "mv", "merge", "rebase", "stash", "apply",
               "am", "cherry-pick", "switch", "branch", "tag", "worktree"}
_PATHS = re.compile(r"""(?:^|[\s='"(>])((?:~|/)[^\s'";|&<>()]+)""")
_OUTPUT = re.compile(r"-o(.+)|--output=(.*)")
# The redirect words that make a whole part a write: a `>` or `>>` on its own, which `&` may lead. A glued one
# (`2>/dev/null`, `>f`) is only checked as a target, so a read that silences its stderr stays a read.
_STANDALONE = {">", ">>", "&>", "&>>"}


_TOOLS = {"codeteam", "codeteam2", "codeteam-land", "watch-agent", "zone-tool", "codeteam-slot", "codeteam-statusline",
         "make", "cd"}


def part_target(words, folder, roots):
    """The harness path one part of a Bash command writes to, or None. Its redirects come first: each file a redirect
    writes is checked against `folder`, the folder the part runs in (the session's cwd, or that of a `cd` before it,
    as part_folders follows them), whatever the part runs. A part that runs one of codeteam's own tools (say, watch,
    push-up, watch-agent, zone-tool...) is how a team uses the harness, not a change to it, so its arguments (the
    manifest path, a message's words) are never read as writes. Any other part is judged by its plain words, its
    words apart from its redirects; a `>` or `>>` standing as a word of its own (`&>` and `&>>` too) makes the whole
    part a write, while a glued one (`2>/dev/null`, `>f`) or an fd move does not. A write runs in `folder`, or a git
    `-C <dir>` in its place. git is judged by its own outputs alone, so a redirect never makes its words or folder
    write targets: a `git archive` writes the file its -o/--output names, resolved against where it runs, and a git
    write (commit, add, push...) lands in the folder it runs in and in its --git-dir, --work-tree and
    `-c core.worktree`. The program a part runs is not what it writes either: `~/.local/bin/uv pip install --python
    <venv>/bin/python` writes into the venv (aimodel #4644)."""
    plain, targets = redirects(words)
    hit = next((t for t in targets if in_harness(resolve(t, folder), roots)), None)
    plain = command_words(plain)
    if hit or not plain or os.path.basename(plain[0]) in _TOOLS:
        return hit
    where = git_folder(plain, folder, resolve)
    redirected = os.path.basename(plain[0]) != "git" and any(w in _STANDALONE for w in words)
    named = _archive_outputs(plain) + _written(plain, where, redirected)
    return next((p for p in named if in_harness(resolve(p, where), roots)), None)


def _written(plain, where, redirected):
    """The words a part writes to, in the order a refusal should name them; [] when it writes nothing. A part writes
    when it is `redirected` (a `>` or `>>` standing as its own word, `&>`/`&>>` included, in a part that is not git),
    when _WRITES matches its plain words, or when it holds a git write (_git_writes). Then its absolute or `~` paths
    and its relative words that are not options (resolved against `where`) are its targets. The folder it runs in is
    one too when the write lands there whatever the arguments: a redirected part, whose program may write anywhere it
    runs (tar -x, curl -o), a git write, or an `ln` given one target, which links into it. A git write's trees (its
    --git-dir, --work-tree and `-c core.worktree` values, as _git_writes places them) are targets as well, since git
    writes in them."""
    writes = list(_WRITES.finditer(" ".join(plain)))
    gits = _git_writes(plain, where)
    if not (writes or gits or redirected):
        return []
    args = [w for w in plain[1:] if not w.startswith("-")]
    named = [m.group(1) for m in _PATHS.finditer(" ".join(plain[1:]))]
    if redirected or gits or any(m["ln"] and len(args) == 1 for m in writes):
        named.append(where)
    return named + [tree for trees in gits for tree in trees] + args


def _git_writes(plain, where):
    """The trees (git_globals) of each git write among `plain`, one list per write: a word whose basename is `git`
    followed by global options and a subcommand in _GIT_WRITES. A relative core.worktree given without --git-dir is
    joined onto the git directory git discovers from `where` (discovered_git_dir). [] when there is no git write."""
    writes = []
    for start in (i for i, word in enumerate(plain) if os.path.basename(word) == "git"):
        rest = plain[start:]
        _, trees, verb, loose = git_globals(rest)
        if verb < len(rest) and rest[verb] in _GIT_WRITES:
            base = discovered_git_dir(resolve(".", where)) if loose else ""
            writes.append(trees + [os.path.join(base, path) for path in loose])
    return writes


def _archive_outputs(words):
    """The files a `git archive` among `words` writes (`-o F`, `-oF`, `--output F`, `--output=F`); [] for any other
    command. git_globals skips git's global options to find the git verb."""
    if os.path.basename(words[0]) != "git":
        return []
    i = git_globals(words)[2]
    if words[i:i + 1] != ["archive"]:
        return []
    rest = words[i + 1:]
    outs = []
    for word, after in zip(rest, rest[1:] + [""]):
        m = _OUTPUT.fullmatch(word)
        outs.append(after if word in ("-o", "--output") else m and (m[1] or m[2]))
    return [o for o in outs if o]
