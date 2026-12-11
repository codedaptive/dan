# intervening_landings: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def intervening_landings(team: Team, base: str, old: str, builds: bool = False,
                         tips: Iterable[str] = ()) -> list[tuple[str, list[str]]]:
    """Landings ancestral to landing but absent from the proven Stage 2 base and the tips can invalidate checked zones.
    builds: leave out a comment-only landing, whose whole diff (merges included) changed no code a build sees (D412).
    A docs-only one stays, and overlapping() drops its documents, so code a merge brought still counts.
    tips: the work orders' tips; a landing already in one was in the tree Stage 2 tested, so it is no overlap (D563)."""
    p = team.dir / "landed.log"
    found = []
    held = (base, *tuple(tips))
    for line in p.read_text().splitlines() if p.exists() else []:
        row = json.loads(line)
        if builds and str(row.get("no_build", "")).startswith("comment-only"):
            continue
        h = row.get("hash")
        if not h or merged_landing(lambda *a: git(team.repo, *a, check=False), h, held):
            continue
        if git(team.repo, "merge-base", "--is-ancestor", h, old, check=False).returncode:
            continue
        first, last = row["range"].split("..")
        files = out(team.repo, "diff", "--name-only", first, last).splitlines()
        found.extend((wo, files) for wo in row["wos"])
    return found
