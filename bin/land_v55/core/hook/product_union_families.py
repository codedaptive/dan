# product_union_families: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def product_union_families(team) -> set[str]:
    """The log families the product's own tracked .gitattributes (on integration, else the base) gives a merge
    attribute. The product decides how those merge; codeteam's info/attributes, which outranks .gitattributes, leaves
    them alone (Orc-Moot #3998, D358: moot's R-244 keeps its root release notes, generated plugin log and per-document
    changelogs out of union, and codeteam's CHANGELOG.md and *_CHANGELOG.md lines overrode that in every worktree)."""
    for ref in (team.integration, team.m.get("base", "main")):
        r = git(team.repo, "show", f"{ref}:.gitattributes", check=False)
        if r.returncode == 0:
            break
    else:
        return set()
    out = set()
    for line in (r.stdout or "").splitlines():
        words = line.split()
        if len(words) < 2 or words[0].startswith("#"):
            continue
        if any(w.lstrip("-!") == "merge" or w.startswith("merge=") for w in words[1:]):
            out.add(union_family(words[0]))
    return out - {""}
