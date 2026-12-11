from __future__ import annotations

host: object


def plain_zit_run(team: Team, folder: Path, zone: str, merge: str | None) -> bool:
    """G4 without ccjin: zit_passes. A zone run alone first asks standing_zit_pass for its tip (zone/<zone> in folder):
    a standing pass is carried and nothing runs (SPEC v5.5 §6 step 5); else zit_passes runs and its G4 row (the tip,
    passed) goes to landed.log. A set run (merge) only runs zit_passes."""
    if merge:
        return host.zit_passes(team, folder, zone)
    tip = host.codeteam_jj._git(["rev-parse", f"zone/{zone}"], folder).stdout.strip()
    carried = host.standing_zit_pass(team, zone, tip)
    if carried:
        print(f"zit {zone}: carried from {carried}: nothing in the zone's reach changed")
        return True
    passed = host.zit_passes(team, folder, zone)
    team.log({"time": host.now(), "zit": f"zone/{zone}", "commit": tip, "passed": passed})
    return passed
