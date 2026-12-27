from __future__ import annotations

import re
from contextlib import nullcontext

import dan.landing.approval.storage as approval_storage
import dan.landing.landing.membership as landing_membership
import dan.landing.moves.paused as moves_paused
from dan.landing.approval.on_integration import on_integration
from dan.landing.approval.set_g4_stale import set_g4_stale
from dan.landing.docs_pass.versions import DOC_LEVEL, LEVELS
from dan.landing.folders.g4_pass_stands import g4_pass_stands
from dan.landing.folders.guards import jj_failures, require_v55
from dan.landing.folders.pinned_zit_pass import pinned_zit_pass
from dan.landing.folders.set_member import set_member
from dan.landing.folders.validation import zone_run_tip
from dan.landing.folders.zones import existing_zone_folder, widen_zone_folder
from dan.landing.queue.followups import load_slow_tests, slow_tests_path
from dan.landing.review.findings import find_finding
from dan.landing.review.fixes import record_fixes
from dan.landing.shared.commands import CONFLICT, GATE, die
from dan.model.errors import JjError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team


def cmd_squash(ports: LandingPorts, team, a):
    """Squash the zone's work since base into one change on base (SPEC v5.5 §7.1), or, while its last squash is still
    out, remake that squash from the zone's tip (settled S-2); a non-empty -m then also replaces that squash's
    description. Exit 2 when ccwuji refuses the squash or rework for a conflict, naming the conflicted files (no
    conflicted squash is made), or because the zone stays paused (exit_on_paused: after-publish left its replay onto
    origin conflicted, and a pause on receipt files only was not settled), naming its folder (and files, as status
    reads them); exit 1 for any other ccwuji refusal.
    Exit 3 without making a squash or rework when the G4 pass is missing or stale at the zone's current tip.
    Exit 5 without a rework while the squash out is on integration in a landing in flight (on_integration: listed in
    LANDING_FILE and not published), naming the zone, the change ID and the landing (SPEC v5.5 §7 step 1).
    The message a first squash writes carries the Doc-Level lines of
    the commits it replaces (origin..zone/<zone>, read once under the lock), one per document at its highest level
    (with_doc_levels), so the docs pass still sees them; a line naming a
    document the squash's net change from origin leaves untouched (squash_paths, read under the lock only when a
    member line or -m names a document) is left out. A rework with -m carries them the same way; without -m it passes
    no message and adds no member level (ccwuji remakes the squash from its caller text, or writes its own subject
    when that text is empty). Each --fixes ID must be an
    open finding, or for a slow#N ID an open slow-tests follow-up, checked before the ZIT lock is taken (exit 1); the
    squash or rework records them under its change ID (record_fixes), after the IDs its zone holds from a withdrawn
    squash, and its publish closes them. A squash or rework that returns widens the zone folder to its zone's paths at
    zone/<zone>'s tip once the ZIT lock is released (widen_zone_folder, wait=True): each try only tries the ZIT lock
    and releases it before waiting out a held ccwuji lock. After the lock, the landing tool approves a docs-seat
    squash itself (docs_seat_squash, from the member subjects read under the lock); otherwise a rework carries the
    approval read under the lock before it (carry_squash_approval)."""
    require_v55(ports, "squash", team)
    fixes = _open_fixes(ports, team, a)
    folder = existing_zone_folder(ports, team, "squash", a.zone)
    key = f"zone/{a.zone}"
    origin = team.m.get("base", "main")
    with jj_failures(ports, f"squash {a.zone}"), ports.history.zit_lock(team.repo, key):
        member = set_member(ports, team, a.zone)
        if member and set_g4_stale(ports, team, a.zone):
            ports.emit(f"{key}: landing set G4 pass missing or stale; run land zit {a.zone} again")
            raise SystemExit(GATE)
        tip = zone_run_tip(ports, folder, a.zone)
        if (g4_pass_stands if member else pinned_zit_pass)(ports, team, a.zone, tip) is None:
            ports.emit(f"{a.zone}: G4 pass missing or stale at {tip}; run land zit {a.zone} again")
            raise SystemExit(GATE)
        members = member_descriptions(ports, team, origin, key)
        subjects = landing_membership.squash_member_subjects(ports, team, origin, key)
        approved = None
        changed = (
            squash_paths(ports, team, origin, key)
            if any(path for path, _ in DOC_LEVEL.findall(f"{members}\n{a.message or ''}"))
            else None
        )
        try:
            if change := ports.history.squash_out(team.repo, folder, origin, key):
                if landed := on_integration(ports, team, change):
                    die(
                        ports,
                        f"squash {a.zone}: {change} is on integration in the landing "
                        f"{' '.join(m['change_id'] for m in landing_membership.landing_members(landed[0]))}"
                        f"{' at ' + landed[0]['position'] if landed[0].get('position') else ''}; squash {a.zone} "
                        "again once that landing publishes or the squash is backed out",
                    )
                approved = approval_storage.approved_commit(ports, team, a.zone)
                relabel = {"message": with_doc_levels(a.message, members, changed)} if a.message else {}
                made = ports.history.rework(team.repo, folder, origin, key, lock=lambda path: nullcontext(), **relabel)
            else:
                message = with_doc_levels(a.message or f"squash {key}", members, changed)
                made = ports.history.squash(team.repo, folder, origin, key, message, lock=lambda path: nullcontext())
        except JjError as e:
            _exit_on_conflict(ports, a.zone, e)
            exit_on_paused(ports, f"squash {a.zone}", e)
            raise
    record_fixes(ports, team, made.change_id, fixes, a.zone, made.commit_id)
    widen_zone_folder(ports, team, a.zone, folder, wait=True)
    ports.emit(f"{'rework' if change else 'squash'} {made.change_id} {made.commit_id}")
    with jj_failures(ports, f"squash {a.zone}"):
        if not landing_membership.docs_seat_squash(ports, team, a.zone, subjects, made) and change:
            landing_membership.carry_squash_approval(ports, team, a.zone, made, approved)


def _exit_on_conflict(ports: LandingPorts, zone: str, e: Exception) -> None:
    """Exit 2 (CONFLICT) naming the conflicted files when ccwuji's refusal is a conflict, as would-merge reports one;
    any other refusal returns, for jj_failures to exit 1. getattr: a JjError without a ccwuji answer has none."""
    answer = getattr(e, "answer", None)
    if not isinstance(answer, dict) or answer.get("outcome") != "conflict":
        return
    ports.emit(f"squash {zone}: conflicted")
    for path in answer.get("files") or []:
        ports.emit(f"  {path}")
    raise SystemExit(CONFLICT)


def _open_fixes(ports: LandingPorts, team: Team, a) -> list[str]:
    """a.fixes in the order given, or die (exit 1): a slow#N ID must be an open entry of the slow-tests follow-ups
    (load_slow_tests), any other ID an open finding. A namespace without fixes (a caller other than the parser) fixes
    none."""
    fixes = getattr(a, "fixes", None) or []
    slow_open = None
    for fid in fixes:
        if re.fullmatch(r"slow#\d+", fid):
            if slow_open is None:
                slow_open = {x.get("id") for x in load_slow_tests(team, ports=ports) if x.get("state") == "open"}
            if fid not in slow_open:
                die(
                    ports,
                    f"squash {a.zone} --fixes {fid}: no open slow-tests follow-up {fid} ({slow_tests_path(team)})",
                    1,
                )
        elif (find_finding(team, fid, ports=ports) or {}).get("state") != "open":
            die(ports, f"squash {a.zone} --fixes {fid}: no open finding {fid} (see findings --open)", 1)
    return fixes


def exit_on_paused(ports: LandingPorts, what: str, e: Exception) -> None:
    """Exit 2 (CONFLICT) when ccwuji refused because a zone is paused (outcome "zone-paused": after-publish left its
    replay onto origin conflicted): print what, the paused folder and what to do, then each file to resolve there
    (paused_replay; no file lines when it answers None). Any other error returns. getattr: a JjError without a ccwuji
    answer has none."""
    answer = getattr(e, "answer", None)
    if not isinstance(answer, dict) or answer.get("outcome") != "zone-paused":
        return
    folder = answer.get("paused_folder")
    # ccwuji's own next step (cd to the folder, then ccwuji resolve with the actor it asks for), not a written-out one.
    ports.emit(
        f"{what}: zone paused in {folder}: its replay onto origin conflicted; next: "
        f"{answer.get('next') or 'ccwuji resolve there'}, then run this again"
    )
    for path in (moves_paused.paused_replay(ports, folder) or {}).get("files", ()):
        ports.emit(f"  {path}")
    raise SystemExit(CONFLICT)


def with_doc_levels(message: str, members: str, changed: set[str] | None) -> str:
    """message, then after a blank line one Doc-Level line per document (sorted by path, the general line last) whose
    highest level over the Doc-Level lines of members and message together is not already stated by a line in message;
    message unchanged when there is nothing to add or remove. members is the member commits' descriptions, joined.
    changed is the collection of repo paths the squash changes, or None for no filtering: with it, a line naming a
    path not in changed is neither added nor kept in message (message's trailing newlines go with it); a line naming
    no path is kept."""

    def kept(path: str | None) -> bool:
        return changed is None or not path or path in changed

    lines = message.splitlines(keepends=True)
    staying = [line for line in lines if not (found := DOC_LEVEL.match(line)) or kept(found[1])]
    if len(staying) != len(lines):
        message = "".join(staying).rstrip("\n")
    highest = {}
    for path, level in DOC_LEVEL.findall(f"{members}\n{message}"):
        if kept(path):
            highest[path] = max(highest.get(path, 0), LEVELS.index(level.lower()))
    stated = {(path, level.lower()) for path, level in DOC_LEVEL.findall(message)}
    added = [
        f"Doc-Level: {path} {LEVELS[rank]}" if path else f"Doc-Level: {LEVELS[rank]}"
        for path, rank in sorted(highest.items(), key=lambda item: (not item[0], item[0]))
        if (path, LEVELS[rank]) not in stated
    ]
    if not added:
        return message
    return message.rstrip("\n") + "\n\n" + "\n".join(added)


def member_descriptions(ports: LandingPorts, team: Team, origin: str, key: str) -> str:
    """The descriptions of the commits origin..key, each followed by a newline, from git log in the team repository
    (the zone's branch is a git branch there)."""
    return ports.history_git(["log", "--format=%B", f"{origin}..{key}"], team.repo).stdout


def squash_paths(ports: LandingPorts, team: Team, origin: str, key: str) -> set[str]:
    """The paths the diff from origin to key changes, both sides of a rename, from git diff in the team repository
    (origin...key, renames split into a deletion and an addition)."""
    out = ports.history_git(["diff", "--name-only", "-z", "--no-renames", f"{origin}...{key}"], team.repo).stdout
    return set(filter(None, out.split("\0")))
