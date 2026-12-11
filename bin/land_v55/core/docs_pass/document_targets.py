# document_targets: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def document_targets(team: Team, tree: Path, levels: dict, base: str, stamps: list[str] = ()) -> dict:
    """Each document's version: its owed level applied once to the newest version already published, at the last
    promotion (base) or by a stamp this promotion carries to base (stamps); a version at or past that is kept (set by
    hand). A stamp's own bump is no hand-set version: the rows owed now were not in what it published (Orc-Moot #4267,
    2026-11-14: CorpusKit's patch, owed after the stamp that published 11.2.0, read 11.1.0 as its base, left the
    document at 11.2.0 and wrote a second 11.2.0 heading)."""
    targets = {}
    for file, level in levels.items():
        path = tree / file
        current = _version(path.read_text()) if path.exists() else None
        if not current:
            continue
        published = [v for v in (_version(git(team.repo, "show", f"{ref}:{file}", check=False).stdout)
                                  for ref in (base, *stamps)) if v]
        before = max(published) if published else None
        targets[file] = max(current, _bump(before, level)) if before and level else current
    return targets
