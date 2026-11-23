# root_links: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- work order trees

def root_links(team, tree):
    """The manifest's [root_links] beside a tree: a request tree or a zone folder (fulcrum's FulcrumKit/Package.swift
    reads ../../moot-pin). A target's {root} and {home} are expanded as v1 expands them; a link that exists stays."""
    links = team.m.get("root_links") or {}
    if not links:
        return
    parent = Path(tree).parent
    parent.mkdir(parents=True, exist_ok=True)
    for name, target in links.items():
        try:
            (parent / name).symlink_to(os.path.expanduser(str(target).replace("{root}", str(team.root))
                                                          .replace("{home}", str(team.root / "team"))))
        except FileExistsError:
            # Made before, or just now by another cut beside this tree: callers hold no folder lock here.
            pass
