from __future__ import annotations

from dan.landing.folders.sets import partner_side
from dan.landing.shared.commands import GATE, die
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def check_retake(ports: LandingPorts, team: Team, rec: dict, pin: dict, partners: list[str]) -> None:
    inputs = (rec["bookmark"], *(partner_side(ports, team, word) for word in partners))
    files = sorted({*_lost(ports, rec["tree"], pin), *_extra(ports, rec["tree"], pin, inputs)})
    if files:
        rec["retake"] = pin
        team.save_wo(rec)
        die(ports, f"join {rec['wo']}: the replay differs from the pinned originals in {', '.join(files)}; "
                   f"nothing joined; originals kept under retake in the request record, tip {pin['tip']}", GATE)


def _lost(ports: LandingPorts, folder: str, pin: dict) -> list[str]:
    history, commits = ports.git_history, pin["commits"]
    missing = set(commits).intersection(history.unmatched_commits(folder, "HEAD", pin["tip"]))
    if not missing:
        return []
    paths, start = [], 0
    for end, oldest in enumerate(commits, 1):
        if end < len(commits) and history.resolve(folder, f"{oldest}^") == commits[end]:
            continue
        chain = commits[start:end]
        start = end
        unmatched = missing.intersection(chain)
        if not unmatched:
            continue
        patch = history.patch(folder, f"{oldest}^", chain[0], binary=True)
        if not patch or history.patch_present(folder, "HEAD", patch):
            continue
        for commit in unmatched:
            paths += history.changed_paths(folder, f"{commit}^", commit)
    return paths


def _extra(ports: LandingPorts, folder: str, pin: dict, inputs: tuple[str, ...]) -> list[str]:
    history, paths = ports.git_history, []
    for commit in history.unmatched_commits(folder, pin["tip"], "HEAD"):
        if any(history.is_ancestor(folder, commit, side) for side in inputs):
            continue
        patch = history.patch(folder, f"{commit}^", commit, binary=True)
        if patch and not history.patch_present(folder, pin["tip"], patch):
            paths += history.changed_paths(folder, f"{commit}^", commit)
    return paths
