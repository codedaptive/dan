# zone_docs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def zone_docs(team, tree, zone):
    """The zone's SPEC and INTERFACE outside docs/_public (the published copies the repo rebuilds): the guard's
    reference docs for the zone named *_SPEC.md or *_INTERFACE.md, and <ZONE>_SPEC.md / <ZONE>_INTERFACE.md anywhere."""
    walls = guard_walls(team, zone)
    stem = zone.replace("-", "").upper()
    names = {f"{stem}_SPEC.md", f"{stem}_INTERFACE.md"}
    found = []
    for f in out(tree, "ls-files").splitlines():
        if f.startswith("docs/_public/"):
            continue
        b = os.path.basename(f)
        if b in names or (walls and b.endswith(("_SPEC.md", "_INTERFACE.md")) and walls.owns_doc(f)):
            found.append(f)
    return found
