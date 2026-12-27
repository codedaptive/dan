from __future__ import annotations

from pathlib import Path

from dan.landing.checks.patch_hash import patch_hash
from dan.landing.checks.record import git_stdout
from dan.landing.folders import sets
from dan.landing.folders.join_view import join_view
from dan.landing.folders.member_joined import member_joined
from dan.landing.folders.names_request import names_request
from dan.landing.folders.recorded_tip import recorded_tip
from dan.landing.folders.require_own_paths_unmoved import require_own_paths_unmoved
from dan.landing.folders.wuji_partners import wuji_partners
from dan.landing.shared.commands import git
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def missing_partner_sides(ports: LandingPorts, team: Team, rec: dict, *, forward: bool = False) -> list[str]:
    if not rec.get("zone") or not rec.get("tree"):
        return []
    record = ports.zone_set(team, rec["zone"])
    if not record or not names_request(record["members"], rec["zone"], rec["wo"]):
        return []
    partners, _, landing_set = join_view(ports, team, rec)
    if landing_set is None:
        return []
    members = {member["zone"]: member["wo"] for member in record["members"]}
    recorded = None
    missing = []
    for word in partners:
        resolved = _resolve_member(ports, team, members, word)
        side = sets.partner_side(ports, team, resolved)
        if _is_ancestor(ports, rec["tree"], side, "HEAD"):
            continue
        if not forward and not _joined_partner(ports, team, resolved):
            missing.append(word)
            continue
        if recorded is None:
            recorded = wuji_partners(ports, rec["tree"])
        tip = recorded_tip(recorded, resolved)
        if forward:
            if not _pin_valid(ports, team, rec, tip, side):
                missing.append(word)
        elif not tip or not _is_ancestor(ports, rec["tree"], tip, side) \
                or not _is_ancestor(ports, rec["tree"], tip, "HEAD"):
            missing.append(word)
    return missing


def _pin_valid(ports: LandingPorts, team: Team, rec: dict, tip: str | None, side: str) -> bool:
    if not tip:
        return False
    tree = Path(rec["tree"])
    try:
        if _is_ancestor(ports, rec["tree"], tip, side):
            return True
        if _is_ancestor(ports, rec["tree"], side, tip):
            return False
        base = git_stdout(ports, tree, "merge-base", tip, side)
        if patch_hash(ports, tree, tip, base) != patch_hash(ports, tree, side, base):
            require_own_paths_unmoved(ports, team, tree, tip, side, [rec])
            require_own_paths_unmoved(ports, team, tree, side, tip, [rec])
        return True
    except RuntimeError:
        return False


def _joined_partner(ports: LandingPorts, team: Team, resolved: str) -> bool:
    zone, slash, wo = resolved.partition("/")
    return bool(slash) and member_joined(ports, team, zone, wo)


def _is_ancestor(ports: LandingPorts, tree: str, ancestor: str, descendant: str) -> bool:
    return not git(ports, tree, "merge-base", "--is-ancestor", ancestor, descendant, check=False).returncode


def _resolve_member(ports: LandingPorts, team: Team, members: dict[str, str], word: str) -> str:
    if "/" not in word and word in members and member_joined(ports, team, word, members[word]):
        return f"{word}/{members[word]}"
    return word
