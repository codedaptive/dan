from __future__ import annotations

from dan.landing.checks.set_pins import set_pins
from dan.landing.folders.member_joined import member_joined
from dan.landing.folders.strip_pin import strip_pin
from dan.landing.folders.tool_check_rows import tool_check_rows
from dan.landing.shared.commands import git
from dan.landing.shared.records import read_record
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def stale_chain(ports: LandingPorts, team: Team, name: str, members: list[dict], upto: str | None = None) -> str:
    pins = _by_label(set_pins(ports, team, members))
    names = {_label(member): _named_members(ports, team, member, members) for member in members}
    off = {label: _rewritten(ports, team, label, others, pins) for label, others in names.items() if others}
    stale = _stale_outward(names, off)
    if not stale or (upto is not None and _strictly_upstream(names, upto).isdisjoint(stale)):
        return ""
    texts = [_stale_text(label, off[label], [other for other in names[label] if other in stale]) for label in stale]
    fixes = [f"codeteam-land {team.manifest} join {_wo(label)} in {_tree(ports, team, label)}" for label in stale]
    fixes.append(f"codeteam-land {team.manifest} tool-check --set {name}")
    return f"stale pins in set {name}: {'; '.join(texts)}; nothing moved; run {', then '.join(fixes)}"


def _label(member: dict) -> str:
    return f"{member['zone']}:{member['wo']}"


def _wo(label: str) -> str:
    return label.partition(":")[2]


def _tree(ports: LandingPorts, team: Team, label: str) -> str:
    return read_record(ports.files, team.wo_file(_wo(label)), {})["tree"]


def _by_label(pins: list[str]) -> dict[str, str]:
    return dict(pin.rsplit("@", 1) for pin in pins)


def _named_members(ports: LandingPorts, team: Team, member: dict, members: list[dict]) -> list[str]:
    zone, wo = member["zone"], member["wo"]
    if member_joined(ports, team, zone, wo):
        return []
    words = {strip_pin(word) for word in ports.request_partners(team, zone, wo)}
    return [_label(other) for other in members
            if other["zone"] != zone and words & {other["zone"], f"{other['zone']}/{other['wo']}"}]


def _rewritten(ports: LandingPorts, team: Team, label: str, others: list[str], pins: dict[str, str]) -> list[str]:
    recorded: dict[str, str] = {}
    for row in tool_check_rows(ports, team, _wo(label)):
        recorded.update(_by_label(row.get("pins", [])))
    tree = _tree(ports, team, label)
    return [other for other in others if other in recorded
            and _not_ancestor(ports, tree, recorded[other], pins[other]) and _not_ancestor(ports, tree, pins[other])]


def _not_ancestor(ports: LandingPorts, tree: str, commit: str, of: str = "HEAD") -> bool:
    return bool(git(ports, tree, "merge-base", "--is-ancestor", commit, of, check=False).returncode)


def _stale_outward(names: dict[str, list[str]], off: dict[str, list[str]]) -> list[str]:
    stale: list[str] = []
    wave = [label for label, others in off.items() if others]
    while wave:
        stale.extend(wave)
        wave = [label for label, others in names.items() if label not in stale and not set(stale).isdisjoint(others)]
    return stale


def _stale_text(label: str, off: list[str], on_stale: list[str]) -> str:
    pins = [f"{other}'s pin" for other in off]
    reasons = ([f"is not on {' or '.join(pins)}"] if off else []) + (
        [f"sits on stale {' and '.join(on_stale)}"] if on_stale else [])
    return f"{label} {' and '.join(reasons)}"


def _strictly_upstream(names: dict[str, list[str]], wo: str) -> set[str]:
    target = next(label for label in names if _wo(label) == wo)
    return {label for label in _upstream(names, target) if target not in _upstream(names, label)} - {target}


def _upstream(names: dict[str, list[str]], label: str) -> set[str]:
    found: set[str] = set()
    waiting = [*names[label]]
    while waiting:
        other = waiting.pop()
        if other not in found:
            found.add(other)
            waiting.extend(names[other])
    return found
