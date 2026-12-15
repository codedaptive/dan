import json
from functools import partial
from pathlib import Path

from dan.landing.api_delta.declarations import api_delta
from dan.landing.comment_only.changes import no_build_kind
from dan.landing.comment_only.entries import entry_members, queue_entry
from dan.landing.comment_only.labels import member_label, set_label
from dan.landing.folders.guards import refuse_request_folder
from dan.landing.interface_changes.callers import interface_changes
from dan.landing.queue.changes import check_work_order
from dan.landing.queue.entries import entry_path
from dan.landing.queue.merge import put_back_set_merge
from dan.landing.queue.steps import test_units
from dan.landing.queue.units import current_units, unit_record_steps, unit_step_keys
from dan.landing.reach.paths import in_scope
from dan.landing.review.orders import tag_wo
from dan.landing.shared.commands import die, out
from dan.landing.shared.records import open_records
from dan.manifest.landing import jin2
from dan.paths.moves import owe_test_moves
from dan.paths.owners import longest_owners
from dan.ports.landing import LandingPorts
from dan.testsel.kinds import kinds_by_name
from dan.testsel.records import unit_record_refusal


def _refuse_unlandable_set(team, names: list[str], *, ports: LandingPorts) -> list[dict]:
    """Refuse a landing set that names a work order twice or one already queued, a member that is a v5.5 request
    folder, or an orc set the v5.4 rules refuse; else the members' records, before any is checked or merged. A queued
    work order whose entry's branches moved past their queued tips is told to cancel the entry and land again."""
    if len(set(names)) != len(names):
        die(ports, "a work order occurs more than once in the landing set")
    for wo in names:
        if p := entry_path(team, wo, ports=ports):
            moved = ports.lane_entry_moved(team, entry_members(json.loads(ports.files.read_text(p))), ports.lane_branch_head)
            die(ports, f"{wo} is already queued" + "".join(
                f"; {w}'s branch moved past the queued tip ({tip[:10]} -> {head[:10]}): land-cancel {wo}, then land {wo}"
                for w, head, tip in moved))
    records = [team.wo(wo) for wo in names]
    for rec in records:
        refuse_request_folder(ports, rec, "land checks and queues git work order trees only")
    refusal = ports.v54_orc_refusal(team, names)
    if refusal:
        die(ports, refusal)
    return records


def _prove_units(team, rec: dict, files: list[str], by_name: bool, alone: bool, *, ports: LandingPorts) -> None:
    """A building member's unit proof, unless its tree has a current unit record. Switch on: a lone work order is
    refused, naming the record commands (D495); a set member is marked `units_on_merge`, and its units run once on the
    set's merged tips (Bob, Q-set-units (a), D547: one member's code may need another's, so it can never make a record
    at its own tip). Switch off: its unit tests run in its own tree (a lone work order; a set runs them once on its
    merged tips, Q-52)."""
    if current_units(team, Path(rec["tree"]), rec["zone"], files, ports=ports):
        return
    if by_name and not alone:
        rec["units_on_merge"] = True
        return
    if by_name:
        die(ports, unit_record_refusal(
            rec["wo"], rec["zone"], out(ports, rec["tree"], "rev-parse", "HEAD"),
            unit_step_keys(team, Path(rec["tree"]), rec["zone"], files, ports=ports),
            [cmd for _, cmd in unit_record_steps(team, Path(rec["tree"]), rec["zone"], files, "dev", ports=ports)]))
    test_units(team, rec, files=files, ports=ports)


def checked_members(team, names: list[str], *, ports: LandingPorts) -> list[tuple[dict, str | None]]:
    """Each member with what it lands as: 'docs-only' or 'comment-only' (no build, no tests: D412), 'test-move' (no
    build; its moved tests run in the integration step or at Stage 6: D576), or None."""
    records = _refuse_unlandable_set(team, names, ports=ports)
    for rec in records:
        put_back_set_merge(rec, ports=ports)
    if refusal := ports.carried_check(team, records, partial(open_records, ports), partial(entry_path, ports=ports)):
        die(ports, refusal)
    stage2 = []
    for rec in records:
        rec["stage2"] = stage2
        rec.pop("slow_tests", None)     # R-26: a flag describes this attempt's Stage 2 only
        rec.pop("units_on_merge", None)     # D547: so is the mark that its units run on the merged tips
        rec.pop("moved_tests", None)        # D576: and the test moves no_build_kind read in this attempt
    members = []
    # Switch off: a set's unit tests run once, on its merged tips (Bob, 2026-11-11, Q-52). Switch on: no unit test
    # runs for a member that has the lead's clean unit record in its own tree; a lone work order without one is
    # refused (D495), and a set member without one is unit-tested on the merged tips (Bob, Q-set-units (a), D547).
    alone = len(records) == 1
    by_name = kinds_by_name(getattr(team, "m", {}).get("env", {}))
    try:
        for rec in records:
            # files are the member's own, not those of a set partner it merged as ordered, which the partner's
            # own check walls; no files: a Doc-Level declaration only, which tests nothing
            files = check_work_order(team, rec, [r for r in records if r is not rec], ports=ports)
            no_build = no_build_kind(ports, team, rec, files)
            if not jin2(team.m) and (by_name or alone) and not no_build:
                _prove_units(team, rec, files, by_name, alone, ports=ports)
            members.append((rec, no_build))
    finally:
        for rec in records:
            team.save_wo(rec)
    return members


def queue_notices(team, rec: dict, a, *, ports: LandingPorts) -> None:
    rec["interface"] = interface_changes(ports, team, rec)
    try:
        rec["api"] = api_delta(ports, team, rec)
    except Exception as e:               # informational: never stops a landing
        rec["api"] = {"removed": [], "changed": [], "added": [], "error": f"{type(e).__name__}: {e}"}
    told = set(rec.get("interface_told", []))
    for sym, zones in rec["interface"].items():
        for z in zones:
            if f"{sym}|{z}" in told:
                continue                # a retry must not repeat an interface notice
            told.add(f"{sym}|{z}")
            team.notify(f"Coord-{z}", "NOTE", f"Interface change coming from zone {rec['zone']} ({rec['wo']}): {sym}. "
                                              "Do not add callers to the old form; your work continues.")
    rec["interface_told"] = sorted(told)
    tag_wo(team, rec, getattr(a, "feature", None), getattr(a, "fixes", None), replace=True, ports=ports)
    if getattr(a, "doc_level", None):
        rec.setdefault("doc_level", []).append({"level": a.doc_level, "doc": getattr(a, "doc", None)})


def stamp_members(team, a, members: list[tuple[dict, str | None]], names: list[str], zones: list[str], reached: list[str], flag: dict | None, tests_s: float, *, ports: LandingPorts) -> str | bool:
    """Each member's Stage 2 outcome on its record (its reach, the set, this run's R-26 measure of its test steps as
    "stage2_tests_s" (D566), and R-26's slow-tests flag and the no-build label, each dropped when this attempt has
    none), then its queue notices. Returns the set's label (set_label); each member's own no-build label
    (member_label) is set only when the whole set skipped its build."""
    label = set_label(members)
    for rec, kind in members:
        rec.update(zones=zones, reach=reached, set=names)
        if jin2(team.m):
            rec.pop("stage2_tests_s", None)
            rec.pop("stage2", None)
            rec["result_ids"] = members[0][0]["result_ids"]
        else:
            rec["stage2_tests_s"] = round(tests_s, 1)
        if flag:
            rec["slow_tests"] = flag
        else:
            rec.pop("slow_tests", None)
        if label:
            rec["no_build"] = member_label(rec, kind)
        else:
            rec.pop("no_build", None)
        queue_notices(team, rec, a, ports=ports)
    return label


def owe_member_moves(team, entry: dict, rec: dict, moves: list[dict], *, ports: LandingPorts) -> None:
    """owe_test_moves for one work order's moves: each moved file's zones are every zone holding it at the longest
    owned entry (longest_owners), so every tied zone owes its tests (moot fact 23bfaa91), else the work order's own
    zone (D576)."""
    for move in moves:
        for zone in sorted(longest_owners(team.zones, move["path"], in_scope) or {rec["zone"]}):
            owe_test_moves(entry, [move], lambda _path, zone=zone: zone)


def stage2_entry(team, wo: str, members: list[tuple[dict, str | None]], base: str, zones: list[str], queued: str, label: str | bool, *, ports: LandingPorts) -> tuple[str, dict]:
    """The note Stage 2's queued line ends with, and the set's queue entry. A set that builds owes Stage 2's
    integration step over its files, which queue-run runs once per batch at landing (rule 13, D554); a set that
    skipped its build owes it only for its tests moved into integration (D576), so a docs-only or comment-only set,
    or one whose moves are all into validation, owes none."""
    files = sorted({path for rec, _ in members for path in rec["files"]})
    entry = queue_entry(wo, members[0][0]["tip"], base, zones, queued, [(rec["wo"], rec["tip"]) for rec, _ in members],
                        files=None if label else files)
    if not label:
        return "; integration step owed at landing", entry
    for rec, _ in members:
        owe_member_moves(team, entry, rec, rec.get("moved_tests", []), ports=ports)
    return f" ({label})", entry
