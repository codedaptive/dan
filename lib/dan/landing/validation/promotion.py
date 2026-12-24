from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterable
from pathlib import Path

from dan.landing.checks.proof import prove_commit
from dan.landing.docs_pass.promotion import stamp_docs
from dan.landing.docs_pass.targets import StampFailed
from dan.landing.folders.coordinators import zone_coordinator
from dan.landing.landing.workspace import Lock, integration_holders
from dan.landing.positions.guard import record_positions
from dan.landing.reach.dependencies import reach
from dan.landing.review.findings import all_findings
from dan.landing.review.records import read_landing_rows, set_inner_commits
from dan.landing.shared.commands import NOT_MOVED, die, git, now, out
from dan.landing.shared.migration import move_tip, stage_rows, v54_unmoved
from dan.landing.shared.records import open_records, save_record
from dan.landing.shared.seat_recipient import seat_recipient
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team

from .checkout import after_promote
from .history import landed_hashes, stage6_passed, validation_rows
from .target import PromotionRefused, ancestry


def closing_commit(finding: dict, landed: dict[str, str]) -> str | None:
    # A named fix must resolve to its landing; a missing landing is not proof of closure in C.
    if finding.get("fixed_by"):
        return landed.get(finding["fixed_by"])
    if finding.get("closed_at"):
        return finding["closed_at"]
    if match := re.match(r"passes (?:in validation at C|at M) ([0-9a-fA-F]+)\b", finding.get("reason") or ""):
        return match[1]
    return None


def promotion_stamp(ports: LandingPorts, team: Team, h: str, base: str) -> None:
    """Queue a later stamp; a stamp failure is reported without holding the proven promotion."""
    try:
        stamp = stamp_docs(ports, team, h, base)
    except (SystemExit, Exception) as ex:
        why = str(ex) if isinstance(ex, StampFailed) else f"{type(ex).__name__}: {ex} (the reason is in validate-run.log)"
        message = f"Document stamp failed for {h}: {why}\nPromoted without a stamp; its documents stay owed to the next one."
        ports.diagnostic(message)
        team.notify(
            seat_recipient(team.m, "orc"), "NOTE",
            " | ".join(x.strip() for x in message.splitlines() if x.strip()),
        )
        return
    if stamp:
        ports.diagnostic(f"Document stamp {stamp} queued for landing; it reaches base with a later promotion.")


def leftover_promotion(path: Path, record: dict, *, requested: str | None = None,
                       refusal: PromotionRefused | None = None) -> PromotionRefused:
    """The refusal for a promote.json left behind: either a promote asked for a different commit (requested), or
    finish_promotion refused the record, leaving it in place (refusal). Names the file, its C and old_integration,
    and the way out."""
    held = (f"{path} holds an unfinished promotion of {record.get('C')} "
            f"(old_integration {record.get('old_integration')})")
    if refusal is None:
        return PromotionRefused(f"{held}; promote {requested} names a different commit. Run "
                                f"`codeteam-land <manifest> promote` with no hash, which finishes the leftover or "
                                f"names what stops it, or clear {path}")
    return PromotionRefused(f"{held} that cannot finish: {_refusing_step(refusal)} refused: {refusal}. "
                            f"Finish that cause and promote again, or clear {path}")


def _refusing_step(refusal: PromotionRefused) -> str:
    # The step is the top-level function finish_promotion called on the way to the refusal. When finish_promotion
    # raised itself, or its direct callee is a nested helper (ancestry's closure is_ancestor), the step is
    # finish_promotion.
    tb = refusal.__traceback__
    while tb is not None and tb.tb_frame.f_code.co_name != "finish_promotion":
        tb = tb.tb_next
    if tb is None or tb.tb_next is None or "<locals>" in tb.tb_next.tb_frame.f_code.co_qualname:
        return "finish_promotion"
    return tb.tb_next.tb_frame.f_code.co_name


def stage7(ports: LandingPorts, team: Team, C: str) -> str:
    """Persist promotion intent before moving refs; replay all effects before deleting that intent."""
    with Lock(ports, team):
        path = team.dir / "promote.json"
        if ports.files.exists(path):
            record = json.loads(ports.files.read_text(path))
        else:
            check_promotion(ports, team, C)
            old_integration = out(ports, team.repo, "rev-parse", team.integration)
            current_base = out(ports, team.repo, "rev-parse", team.m.get("base", "main"))
            if current_base == old_integration and (C == current_base or ancestry(ports, team)(C, current_base)):
                return current_base
            record = {"C": C, "old_integration": old_integration, "time": now(ports)}
            save_record(ports, path, record)
        try:
            finish_promotion(ports, team, record)
        except PromotionRefused as ex:
            raise leftover_promotion(path, record, refusal=ex) from ex
        ports.files.remove(path)
        return record["C"]


def check_promotion(ports: LandingPorts, team: Team, C: str) -> None:
    T = move_tip(ports, team)
    if T is not None and C != T and not ancestry(ports, team)(T, C):
        raise PromotionRefused(f"{C} is before the v5.4 move-over tip {T}")
    if C in set_inner_commits(team, ports=ports):
        raise PromotionRefused(f"{C[:10]} is inside a --with set's landing; only the set's last commit holds all of it")
    if jin2(team.m):
        if prove_commit(ports, team, C)["exit"]:
            raise PromotionRefused(f"{C} is not proven by Jin")
    elif not stage6_passed(stage_rows(team, validation_rows(ports, team), T), C):
        raise PromotionRefused(f"{C} has no passing Stage 6 validation; every test must pass")
    if blocked := unfixed_failures(C, all_findings(team, ports=ports), landed_hashes(ports, team), ancestry(ports, team)):
        raise PromotionRefused(f"{C} has test failures not fixed at or before it: {', '.join(blocked)}")
    if not ancestry(ports, team)(C, team.landing):
        raise PromotionRefused(f"{C[:10]} is not on {team.landing}")
    if not team.lab and (holders := integration_holders(ports, team)):
        raise PromotionRefused("landing or integration is checked out in " + ", ".join(holders))
    if out(ports, team.repo, "rev-parse", "--abbrev-ref", "HEAD") != team.m.get("base", "main"):
        raise PromotionRefused(f"the base checkout {team.repo} is not on {team.m.get('base', 'main')}")


def finish_promotion(ports: LandingPorts, team: Team, record: dict) -> None:
    C, old = record["C"], record["old_integration"]
    base = team.m.get("base", "main")
    if out(ports, team.repo, "rev-parse", "--abbrev-ref", "HEAD") != base:
        raise PromotionRefused(f"the base checkout {team.repo} is not on {base}")
    if not ancestry(ports, team)(C, base):
        result = git(ports, team.repo, "merge", "--ff-only", "-q", C, check=False,
                     env=dict(ports.env, **{ports.land_tool_env: "1"}))
        if result.returncode:
            raise PromotionRefused(f"the base checkout {team.repo} could not move to {C[:10]}: "
                                   f"{(result.stderr or result.stdout).strip()[-400:]}")
        record_positions(ports, team, {f"refs/heads/{base}": C}, "promote")
    sync_integration(ports, team)
    team.log({"time": now(ports), "promote": C, "to": base})
    promoted_notices(ports, team, old, C)
    after_promote(ports, team, old, C)
    promotion_stamp(ports, team, C, old)
    ports.stdout(f"promoted {C[:10]} to {base}")


def sync_integration(ports: LandingPorts, team: Team) -> bool:
    base = out(ports, team.repo, "rev-parse", team.m.get("base", "main"))
    old = out(ports, team.repo, "rev-parse", team.integration)
    if old == base:
        return False
    if not team.lab and (holders := integration_holders(ports, team)):
        raise PromotionRefused("landing or integration is checked out in " + ", ".join(holders))
    if not ancestry(ports, team)(old, base):
        raise PromotionRefused(f"{team.integration} is not an ancestor of base; refusing to overwrite it")
    result = git(ports, team.repo, "update-ref", f"refs/heads/{team.integration}", base, old, check=False,
                 env=dict(ports.env, **{ports.land_tool_env: "1"}))
    if result.returncode:
        raise PromotionRefused(f"could not sync {team.integration} to base: {result.stderr.strip()}")
    record_positions(ports, team, {f"refs/heads/{team.integration}": base}, "sync-integration")
    return True


def unfixed_failures(C: str, findings: Iterable[dict], landed: dict[str, str],
                     is_ancestor: Callable[[str, str], bool]) -> list[str]:
    blocked = []
    for finding in findings:
        if "test" not in finding:
            continue
        if finding["state"] == "dropped":
            continue                    # Bob, 2026-11-11 (Q-49): a dropped finding holds nothing; its reason stays on record
        if not any(commit == C or is_ancestor(commit, C) for commit in finding.get("Ms", []) + finding.get("commits", [])):
            continue
        closing = closing_commit(finding, landed)
        if finding["state"] != "closed" or closing is None or not (closing == C or is_ancestor(closing, C)):
            blocked.append(finding["id"])
    return blocked


def promotion_target(ports: LandingPorts, team: Team) -> str | None:
    T = move_tip(ports, team)
    rows = stage_rows(team, validation_rows(ports, team), T)
    is_ancestor = ancestry(ports, team)
    findings, landed, inner = list(all_findings(team, ports=ports)), landed_hashes(ports, team), set_inner_commits(team, ports=ports)
    return next((row["commit"] for row in reversed(rows)
                 if row["commit"] not in inner and (T is None or row["commit"] == T or is_ancestor(T, row["commit"]))
                 and (prove_commit(ports, team, row["commit"])["exit"] == 0 if jin2(team.m) else stage6_passed(rows, row["commit"])) and is_ancestor(row["commit"], team.landing)
                 and not unfixed_failures(row["commit"], findings, landed, is_ancestor)), None)


def promoted_notices(ports: LandingPorts, team: Team, old: str, new: str) -> None:
    files = out(ports, team.repo, "diff", "--name-only", old, new).splitlines()
    is_ancestor = ancestry(ports, team)
    wos = [wo for row in read_landing_rows(team, ports=ports) if row.get("hash") and is_ancestor(row["hash"], new)
           and not is_ancestor(row["hash"], old) for wo in row.get("wos", [])]
    for to, zones in promotion_coordinators(ports, team, files).items():
        team.notify(to, "NOTE", f"Promoted {new} ({', '.join(wos) or 'no recorded work orders'}) to base and integration; "
                    f"changes your zones: {', '.join(zones)}; merge integration at your next stopping point.")
    msg = f"{team.m.get('base', 'main')} promoted to {new[:10]} (Stage 6 passed at {new[:10]})."
    team.notify(seat_recipient(team.m, "orc"), "PUSHED", msg)
    for assistant in team.m.get("assistants") or []:
        if (assistant.get("role") or assistant.get("name") or "").lower() == "backporter":
            team.notify(assistant.get("name"), "PUSHED", msg + " Ship it: your EE checks on the new tip, then push it to GitHub.")


def promotion_coordinators(ports: LandingPorts, team: Team, files: list[str]) -> dict[str, list[str]]:
    reached = set(reach(ports, team, team.repo, files)) if files else set()
    if files:
        reached.add("orc")
    open_zones = {rec["zone"] for _, rec in open_records(ports, team)}
    coordinators = {}
    for zone in sorted(open_zones & reached):
        to = zone_coordinator(team, zone)
        coordinators.setdefault(to, []).append(zone)
    return coordinators


def cmd_promote(ports: LandingPorts, team: Team, args) -> str:
    """Finish a leftover promote.json, or promote the requested (resolved by commit_of to its full commit) or newest
    eligible validated landing. A HASH commit_of reads no commit from (a bare @ among them) is refused before
    anything reaches stage7. A leftover is refused, its file kept, when HASH names a different commit from its C,
    and when its replay is refused. Refused under [land] v55, where the base moves at publish (G8)."""
    if team.v55:
        die(ports, "promote is not used under [land] v55: the base moves at publish (G8)")

    def requested() -> str:
        return ports.commit_of(team.repo, args.hash) or die(ports, f"{args.hash} is not a commit")

    try:
        pending = team.dir / "promote.json"
        if not ports.files.exists(pending):
            if v54_unmoved(ports, team):
                die(ports, NOT_MOVED)
            C = requested() if args.hash else promotion_target(ports, team)
            if C is None:
                raise PromotionRefused("nothing has passing Stage 6 validation with failures fixed at or before it")
            return stage7(ports, team, C)
        record = json.loads(ports.files.read_text(pending))
        if args.hash is not None:
            if requested() != ports.commit_of(team.repo, record["C"]):
                raise leftover_promotion(pending, record, requested=args.hash)
        return stage7(ports, team, record["C"])
    except PromotionRefused as ex:
        die(ports, str(ex))
