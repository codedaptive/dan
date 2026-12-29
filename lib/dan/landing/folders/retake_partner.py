from __future__ import annotations

from dan.landing.folders.check_retake import check_retake
from dan.landing.folders.sets import partner_side
from dan.landing.shared.commands import GATE, die
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def retake_partner(
    ports: LandingPorts, team: Team, rec: dict, partners: list[str], status: dict | None,
) -> dict | None:
    pinned = "retake" in rec
    if not pinned:
        if not _stale(ports, team, rec, partners, status):
            return None
        rec["retake"] = _originals(ports, rec, status)
        team.save_wo(rec)
    pin = rec["retake"]
    if not pin.get("released"):
        _release(ports, team, rec, pinned)
        pin["released"] = True
        team.save_wo(rec)
    check_retake(ports, team, rec, pin, partners)
    rec.pop("merge_parents", None)
    team.save_wo(rec)
    return pin


def _stale(ports: LandingPorts, team: Team, rec: dict, partners: list[str], status: dict | None) -> bool:
    held = {p["tip"]: f"{p['zone']}/{p['request'].removeprefix('rwt-')}" if p.get("request") else p["zone"]
            for p in (status or {}).get("partners", ())}
    return not all(
        any(ports.git_history.is_ancestor(team.repo, tip, partner_side(ports, team, word))
            for word in ([held[tip]] if tip in held else partners))
        for tip in rec.get("merge_parents", [])[1:] or held
    )


def _originals(ports: LandingPorts, rec: dict, status: dict | None) -> dict:
    history, folder = ports.git_history, rec["tree"]
    tip = history.resolve(folder)
    boundary, parents = rec.get("zone_boundary"), rec.get("merge_parents", [])
    held = [partner["tip"] for partner in (status or {}).get("partners", ())]
    inputs = tuple(filter(None, (rec["bookmark"], boundary, *parents[1:], *held)))
    commits = [commit.oid for commit in history.log(folder, (tip,), exclude=inputs, merges=False)]
    return {"tip": tip, "base": rec.get("base"),
            "zone_boundary": boundary, "merge_parents": parents, "commits": commits, "held": held}


def _release(ports: LandingPorts, team: Team, rec: dict, pinned: bool) -> None:
    try:
        ports.history.release_folder(rec["tree"])
    except JjError as error:
        answer = error.answer or {}
        if answer.get("exit") != GATE:
            raise
        if not pinned:
            del rec["retake"]
            team.save_wo(rec)
        die(ports, f"join {rec['wo']}: release refused: {error}; files: {', '.join(answer.get('files', ()))}", GATE)
