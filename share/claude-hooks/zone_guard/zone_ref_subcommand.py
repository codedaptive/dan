import shlex
import subprocess

from git_globals import git_globals
from zone_guard.zone_ref_shell import zone_ref_shell

# git's builtins (`git --list-cmds=builtins`, git 2.56): git runs a builtin before it looks for an alias of the
# same name, so a builtin's name is never resolved as an alias (and costs no `git config` call).
_BUILTINS = frozenset("""
add am annotate apply archive backfill bisect blame branch bugreport bundle cat-file check-attr check-ignore
check-mailmap check-ref-format checkout checkout--worker checkout-index cherry cherry-pick clean clone column commit
commit-graph commit-tree config count-objects credential credential-cache credential-cache--daemon credential-store
describe diagnose diff diff-files diff-index diff-pairs diff-tree difftool fast-export fast-import fetch fetch-pack
fmt-merge-msg for-each-ref for-each-repo format-patch format-rev fsck fsck-objects fsmonitor--daemon gc
get-tar-commit-id grep hash-object help history hook index-pack init init-db interpret-trailers last-modified log
ls-files ls-remote ls-tree mailinfo mailsplit maintenance merge merge-base merge-file merge-index merge-ours
merge-recursive merge-recursive-ours merge-recursive-theirs merge-subtree merge-tree mktag mktree multi-pack-index mv
name-rev notes pack-objects pack-redundant pack-refs patch-id pickaxe prune prune-packed pull push range-diff
read-tree rebase receive-pack reflog refs remote remote-ext remote-fd repack replace replay repo rerere reset restore
rev-list rev-parse revert rm send-pack shortlog show show-branch show-index show-ref sparse-checkout stage stash
status stripspace submodule--helper switch symbolic-ref tag unpack-file unpack-objects update-index update-ref
update-server-info upload-archive upload-archive--writer upload-pack url-parse var verify-commit verify-pack
verify-tag version whatchanged worktree write-tree
""".split())

_HOPS = 5   # an alias may name another alias


def zone_ref_subcommand(args, folder, aliases):
    """The words of the git command `args` (the words after `git`) from its subcommand on, with aliases expanded:
    a name that is not a builtin is looked up in `aliases` (the command's own `-c alias.NAME=VALUE`, NAME
    lower-cased) and then in the repository at `folder` (`git -C <folder> config --get alias.NAME`), up to five
    hops; the expansion's words, after any global options it carries, replace the name. Empty when there is no
    subcommand or the alias runs a shell command (`!`); a shell alias whose text names a zone ref is refused
    (zone_ref_shell)."""
    words = args[git_globals(["git", *args])[2] - 1:]
    for _ in range(_HOPS):
        if not words or words[0] in _BUILTINS:
            break
        name = words[0]
        expansion = aliases.get(name.lower())
        if expansion is None:
            found = subprocess.run(["git", "-C", str(folder), "config", "--get", f"alias.{name}"],
                                   capture_output=True, text=True)
            expansion = found.stdout.strip() if found.returncode == 0 else None
        if not expansion:
            break
        if expansion.startswith("!"):
            zone_ref_shell(name, expansion)
            return []
        try:
            expanded = shlex.split(expansion)
        except ValueError:
            break
        words = expanded[git_globals(["git", *expanded])[2] - 1:] + words[1:]
    return words
