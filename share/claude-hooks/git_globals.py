"""git's global options, the words between `git` and its subcommand; git_folder.py and harness_guard/part_target.py
use it."""
import os

# The global options that take the next word as their value (`man git`; git also reads --namespace, --config-env and
# --attr-source's value from the next word). Any other word starting with `-` is one word: a flag (--no-pager,
# --bare, --exec-path...) or a long option with its value after `=`.
_VALUED = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source"}


def git_globals(words):
    """git's global options in `words`, words[0] being the git program: the `-C` values in order; the trees git works
    on: the --git-dir and --work-tree values in order (`--git-dir D` or `--git-dir=D`), then each `-c core.worktree=P`
    (_core_worktrees); and the index of the subcommand, len(words) when there is none (a bare `git`, or a value-taking
    option as the last word)."""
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
    git_dir = ([value for option, value in seen if option == "--git-dir"] or [".git"])[-1]
    configs = [value for option, value in seen if option == "-c"]
    return [value for option, value in seen if option == "-C"], trees + _core_worktrees(configs, git_dir), i


def _core_worktrees(configs, git_dir):
    """The paths the `-c` values `configs` set core.worktree to (the key read case-insensitively). git resolves a
    relative core.worktree against the git directory, `git_dir`, not the folder it runs in, so a relative path is
    joined onto it (`.git/../../R`); an absolute or `~` path is kept as it is."""
    paths = []
    for key, eq, path in (config.partition("=") for config in configs):
        if eq and key.lower() == "core.worktree":
            paths.append(path if path.startswith(("/", "~")) else os.path.join(git_dir, path))
    return paths
