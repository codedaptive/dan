from dan.hooks.zone_guard.zone_ref import zone_ref
from dan.hooks.zone_guard.zone_ref_words import zone_ref_words

# For each command: its short options that take a value, its long options (`git <command> -h`, git 2.56) for
# long_option's abbreviations, the long ones that take the next word as their value, and the options that create
# or reset a branch to the value's name.
_OPTIONS = {
    "checkout": ("bBU", """
        guess overlay auto-advance quiet recurse-submodules progress merge conflict detach track force orphan
        overwrite-ignore ignore-other-worktrees ours theirs patch unified inter-hunk-context ignore-skip-worktree-bits
        pathspec-from-file pathspec-file-nul""",
                 "conflict orphan unified inter-hunk-context pathspec-from-file", {"B"}),
    "switch": ("cC", """
        create force-create guess discard-changes quiet recurse-submodules progress merge conflict detach track force
        orphan overwrite-ignore ignore-other-worktrees""",
               "create force-create conflict orphan", {"C", "--force-create"}),
    "worktree": ("bB", "force orphan detach checkout lock reason quiet track guess-remote relative-paths", "reason",
                 {"B"}),
}


def zone_ref_force_create(sub, rest):
    """The zone ref (zone_ref) that `git checkout -B NAME`, `git switch -C NAME` (or --force-create) or
    `git worktree add -B NAME` (`sub`, with the words `rest`) would reset to another commit, else None. The new
    branch's start point (`git checkout -B mine zone/x`) is only read."""
    if sub == "worktree":
        if rest[:1] != ["add"]:
            return None
        rest = rest[1:]
    short, longs, valued, resets = _OPTIONS[sub]
    opts = zone_ref_words(rest, short, longs, valued)[0]
    return next((value for option, value in opts if option in resets and value and zone_ref(value)), None)
