import os

from dan.hooks.words.git_globals import git_globals
from dan.hooks.harness_guard.discovered_git_dir import discovered_git_dir
from dan.hooks.harness_guard.resolve import resolve

# The git subcommands that write in the repository git runs on.
_GIT_WRITES = {"commit", "add", "push", "checkout", "reset", "restore", "rm", "mv", "merge", "rebase", "stash", "apply",
               "am", "cherry-pick", "switch", "branch", "tag", "worktree"}


def git_writes(ctx, plain: list[str], where: str, envs: dict) -> tuple[bool, list[str], list[str]]:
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
            base = discovered_git_dir(ctx, resolve(ctx, ".", where)) if loose else ""
            wrote = True
            trees += found + [os.path.join(base, path) for path in loose]
            blind += unknown
    return wrote, trees, blind
