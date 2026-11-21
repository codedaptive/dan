# root_links: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- work order trees

def root_links(team, tree):
    """The manifest's [root_links] beside a tree (forge's Package.swift finds the CE SDK at ../mootx01-ce-sdk), as v1
    puts them beside every worktree."""
    parent = Path(tree).parent
    for name, target in (team.m.get("root_links") or {}).items():
        link = parent / name
        if not link.exists() and not link.is_symlink():
            parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(os.path.expanduser(target))
