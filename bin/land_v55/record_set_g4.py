from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def record_set_g4(team: Team, name: str, zone: str, commits: dict, trees: dict, origin: str) -> None:
    """Write the zone's G4 pass into set name's "g4": the zone's commit, each partner's, each partner's tree (which
    squash compares, so a partner's new commit with the same tree, such as its own squash, counts as unmoved), the
    zone's origin (the newest base commit in its ancestry, which squash compares to tell a move onto a new origin) and
    the time. The sets file is read again here, not taken from before the run, which narrows the window in which a
    partner's G4 written meanwhile is lost; no lock covers the read-modify-write, so two partner zits writing at once
    can still lose one pass. A lost pass is safe: squash then refuses for want of it and asks for zit again. A set
    ended or renamed during the run gets nothing: the pass is for a set that no longer exists, and the line says
    so."""
    path = team.dir / host.SETS_FILE
    sets = host.json.loads(path.read_text())
    if name not in sets:
        print(f"zit {zone}: set {name} is gone; the pass is not recorded")
        return
    sets[name]["g4"][zone] = {"zone": commits[zone],
                              "partners": {partner: commit for partner, commit in commits.items() if partner != zone},
                              "trees": trees,
                              "origin": origin,
                              "time": host.now()}
    host.save_record(path, sets)
