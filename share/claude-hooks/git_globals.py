"""git's global options, the words between `git` and its subcommand; git_folder.py and harness_guard/part_target.py
use it."""
import os

# The global options that take the next word as their value (`man git`; git also reads --namespace, --config-env and
# --attr-source's value from the next word). Any other word starting with `-` is one word: a flag (--no-pager,
# --bare, --exec-path...) or a long option with its value after `=`.
_VALUED = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source"}


def git_globals(words):
    """git's global options in `words`, words[0] being the git program: the `-C` values in order; the trees git works
    on that need no folder to place: the --git-dir and --work-tree values in order (`--git-dir D` or `--git-dir=D`),
    then the `-c core.worktree=P` values _core_worktrees places; the index of the subcommand, len(words) when there is
    none (a bare `git`, or a value-taking option as the last word); and the relative core.worktree values given
    without --git-dir, which git takes from the git directory it discovers from where it runs, so the caller places
    them."""
    seen = []
    i = 1
    while i < len(words) and words[i].startswith("-"):
        word = words[i]
        option, glued, value = word.partition("=") if word.startswith("--") else (word, "", "")
        if not glued and option in _VALUED and i + 1 < len(words):
            i += 1
            glued, value = "=", words[i]
        if glued:
            seen.append((option, value))
        i += 1
    trees = [value for option, value in seen if option in ("--git-dir", "--work-tree")]
    git_dir = next((value for option, value in reversed(seen) if option == "--git-dir"), None)
    placed, discovered = _core_worktrees([value for option, value in seen if option == "-c"], git_dir)
    return [value for option, value in seen if option == "-C"], trees + placed, i, discovered


def _core_worktrees(configs, git_dir):
    """The paths the `-c` values `configs` set core.worktree to (the key read case-insensitively), as two lists: those
    placed here, and the relative ones whose git directory git discovers. git resolves a relative core.worktree
    against the git directory: the last --git-dir value when given (`git_dir`, else None), onto which it is joined
    (`D/../../R`); without one it goes in the second list. An absolute or `~` path is placed as it is."""
    placed, discovered = [], []
    for key, eq, path in (config.partition("=") for config in configs):
        if not (eq and key.lower() == "core.worktree"):
            continue
        if path.startswith(("/", "~")):
            placed.append(path)
        elif git_dir is not None:
            placed.append(os.path.join(git_dir, path))
        else:
            discovered.append(path)
    return placed, discovered
