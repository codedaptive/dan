# root_links: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

# ---------------------------------------------------------------- work order trees

def root_links(team, tree):
    """The manifest's [root_links] beside a tree: a request tree or a zone folder (forge's Package.swift finds the CE
    SDK at ../mootx01-ce-sdk). A target's {root} and {home} are expanded as v1 expands them; a link that exists stays."""
    links = team.m.get("root_links") or {}
    if not links:
        return
    parent = Path(tree).parent
    for name, target in links.items():
        link = parent / name
        if not link.exists() and not link.is_symlink():
            parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(os.path.expanduser(str(target).replace("{root}", str(team.root))
                                               .replace("{home}", str(team.root / "team"))))
