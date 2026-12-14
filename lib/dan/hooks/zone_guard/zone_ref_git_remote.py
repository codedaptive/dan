from dan.hooks.zone_guard.configured_remote_move import configured_remote_move
from dan.hooks.zone_guard.shell_rewrites import shell_rewrites
from dan.hooks.zone_guard.zone_ref_remote_add import zone_ref_remote_add

# The `git remote` subcommands that write the refs remote.<name>.fetch maps (`git help remote`): update runs
# `git fetch` for the remotes or groups it names (every remote when none), and prune deletes the refs a fetch
# refspec's destination holds that the remote no longer has. rename moves only refs/remotes/<old>/* to
# refs/remotes/<new>/*, and a remote name holding `..` is refused by git, so it never reaches refs/heads/zone/*.
_FETCHING = ("update", "prune")


def zone_ref_git_remote(ctx, rest, where):
    """The word refused when `git remote` with the words `rest` writes a zone ref, else None. update and prune are
    judged as a fetch reads config (configured_remote_move, `where` being its (folder, the git command's words after
    `git`, its VAR=value prefix, the -c options its alias expansions carried)): a remote.<name>.fetch with a zone
    destination is returned as `KEY VALUE`. Every other subcommand is judged by zone_ref_remote_add (add --mirror,
    add -f). A subcommand the shell rewrites (shell_rewrites: `git remote $S origin`) is returned as the word, since
    it may be any of them. git remote's only own option, -v, comes before the subcommand, so the subcommand is the
    first word that is not an option."""
    sub = next((word for word in rest if not word.startswith("-")), None)
    if sub is not None and shell_rewrites(sub):
        return sub
    if sub in _FETCHING:
        return configured_remote_move(ctx, "fetch", *where)
    return zone_ref_remote_add(ctx, rest, where)
