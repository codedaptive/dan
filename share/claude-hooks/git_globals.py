"""git's global options, the words between `git` and its subcommand; git_folder.py, archive_outputs.py,
harness_guard/git_writes.py and zone_guard/zone_ref_subcommand.py, read_config.py, unreadable_config.py,
zone_ref_for_each_repo.py and refuse_scratch_commit.py use it."""
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shell_value import shell_value

# The global options that take the next word as their value (`man git`; git also reads --namespace, --config-env and
# --attr-source's value from the next word). Any other word starting with `-` is one word: a flag (--no-pager,
# --bare, --exec-path...) or a long option with its value after `=`.
_VALUED = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source"}


def git_globals(words, envs):
    """git's global options in `words`, words[0] being the git program, and the variables `envs` the part runs with
    (its VAR=value prefixes, env's, and those set earlier on the command line): the `-C` values in order; the trees
    git works on that need no folder to place: GIT_DIR and GIT_WORK_TREE from `envs`, the --git-dir and --work-tree
    values in order (`--git-dir D` or `--git-dir=D`), then the core.worktree values _core_worktrees places; the index
    of the subcommand, len(words) when there is none (a bare `git`, or a value-taking option as the last word); the
    relative core.worktree values given with no git directory (--git-dir or GIT_DIR), which git takes from the git
    directory it discovers from where it runs, so the caller places them; and each `--config-env=core.worktree=VAR`
    whose VAR `envs` does not assign, a worktree that cannot be known here, followed by each tree or relative
    core.worktree value that cannot be known either. The caller expands the variables in `words` and in the values of
    `envs`; a value still holding `$` or a backtick (shell_value) cannot be known, a git directory among them
    included, which makes the core.worktree joined onto it unknown too."""
    seen, i = _options(words)
    trees = [envs[name] for name in ("GIT_DIR", "GIT_WORK_TREE") if name in envs]
    trees += [value for option, value in seen if option in ("--git-dir", "--work-tree")]
    git_dir = next((value for option, value in reversed(seen) if option == "--git-dir"), envs.get("GIT_DIR"))
    configs, blind = _configs(seen, envs)
    placed, discovered = _core_worktrees(configs, git_dir)
    blind += [path for path in trees + placed + discovered if shell_value(path, {}) is None]
    return [value for option, value in seen if option == "-C"], trees + placed, i, discovered, blind


def _options(words):
    """The global options with a value among `words` as (option, value) pairs in order, and the index of the first
    word after them."""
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
    return seen, i


def _configs(seen, envs):
    """The config values among the options `seen`, in order: each `-c` value, and each `--config-env NAME=VAR` whose
    NAME is core.worktree as `NAME=<VAR's value in envs>`. git splits that value at its last `=`. Those whose VAR
    `envs` does not assign come back apart, as `--config-env=NAME=VAR`: the variable may come from the session's
    environment, which the guard cannot see."""
    configs, blind = [], []
    for option, value in seen:
        name, _, var = value.rpartition("=")
        if option == "-c":
            configs.append(value)
        elif option == "--config-env" and name.lower() == "core.worktree":
            if var in envs:
                configs.append(f"{name}={envs[var]}")
            else:
                blind.append(f"--config-env={value}")
    return configs, blind


def _core_worktrees(configs, git_dir):
    """The paths the config values `configs` set core.worktree to (the key read case-insensitively), as two lists:
    those placed here, and the relative ones whose git directory git discovers. git resolves a relative core.worktree
    against the git directory: the last --git-dir value, else GIT_DIR (`git_dir`, else None), onto which it is joined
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
