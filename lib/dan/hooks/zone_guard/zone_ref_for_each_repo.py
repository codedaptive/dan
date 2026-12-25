from dan.hooks.words.git_globals import git_globals
from dan.hooks.words.config import GIT_ROUTE
from dan.hooks.words.deny import deny
from dan.hooks.words.long_option import long_option
from dan.hooks.zone_guard.zone_ref_subcommand import GIT_BUILTINS

# `git for-each-repo -h` (git 2.56): its options; --config takes the next word when it has no `=`.
_LONGS = ("--config", "--keep-going")
# The subcommands zone_ref_move judges from the config of the repository they run in (an alias's expansion, a
# remote's refspecs, an alias set by `git config`): for-each-repo runs in repositories the guard cannot see.
_READS_CONFIG = {"fetch", "pull", "push", "send-pack", "remote", "config"}


def zone_ref_for_each_repo(ctx, rest, aliases, envs):
    """Refuses (deny) `git for-each-repo` with the words `rest` when the git command it runs in each repository
    (`git -C <repo> <its words>`: the words after its options and an optional `--`) moves a zone ref. That command is
    judged by zone_ref_move with the folder unknown and `aliases` and `envs` (the -c aliases git hands on to it, and
    its VAR=value prefix); one whose subcommand is not a builtin (an alias of each repository's own config) or one
    zone_ref_move judges from that config (_READS_CONFIG) is refused, since the guard cannot read the config."""
    words = iter(rest)
    command = []
    for word in words:
        if word == "--" or not word.startswith("-"):
            command = list(words) if word == "--" else [word, *words]
            break
        name, eq, _ = word.partition("=")
        if long_option(name, _LONGS) == "--config" and not eq:
            next(words, None)
    if not command:
        return
    start = git_globals(["git", *command], envs)[2] - 1
    sub = command[start] if start < len(command) else None
    if sub is not None and (sub not in GIT_BUILTINS or sub in _READS_CONFIG):
        deny(GIT_ROUTE + f"git for-each-repo running `git {sub}`: the config of the repositories it runs in, which "
             "the guard cannot see, decides what it moves, and a lane may not move its zone ref (the guard's "
             "generated-write check reads the request's base from it); run the git "
             "command in each repository on its own (git -C <folder> ...)")
    zone_ref_move = ctx.zone_ref_move
    zone_ref_move(ctx, command, None, aliases, envs)
