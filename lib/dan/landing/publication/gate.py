"""One evidence decision and one approvals critical section per publication."""

import dan.landing.landing.unapproved as unapproved
from dan.landing.checks.g7_failure_lines import g7_failure_lines
from dan.landing.checks.proof import gate, result_ids
from dan.landing.land_files import LANDING_FILE
from dan.landing.moves.locks import approvals_lock
from dan.landing.publication.checkout_refusal import refuse_stale_checkout
from dan.landing.publication.journal import record_g7_tested
from dan.landing.publication.push_heads import push_heads
from dan.landing.records.by_hand_g7 import BY_HAND_G7, by_hand_g7
from dan.landing.records.evidence import (
    add_evidence,
    record_publish_evidence,
)
from dan.landing.records.g7_failed import g7_failed
from dan.landing.shared.commands import GATE, die, out
from dan.landing.shared.records import save_record
from dan.manifest.landing import jin2
from dan.model.errors import PublishRefused


def integration_tip(ports, team, folder):
    tip = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    if not tip or out(ports, folder, "rev-parse", "HEAD") != tip:
        die(ports, "G7: integration and its worktree disagree; nothing published", GATE)
    return tip


def prove_landing(ports, team, folder, rec):
    """Pin a successful G7 to integration, including a docs stamp made after G6."""
    tip = integration_tip(ports, team, folder)
    answer = gate(ports, team, folder, level="rit", base=rec.get("base"), timing=("G7", tip, rec.get("zone", "orc")))
    rec.pop("g7_tested", None)
    rec.pop("g7_jin_failed", None)
    rec["result_ids"] = []
    if answer["exit"] not in (0, 1) or tip != integration_tip(ports, team, folder):
        return False
    rec["result_ids"] = result_ids(answer)
    if not answer["exit"]:
        rec["g7_tested"] = tip
        return True
    if lines := g7_failure_lines(answer):
        rec["g7_jin_failed"] = lines
    return False


def _jin_evidence(ports, team, rec, tip, no_new_failure):
    if no_new_failure:
        return "g7-no-new-failure"
    if rec.get("g7_tested") == tip and "result_ids" in rec:
        return "ccjin-proven"
    _by_hand_g7(ports, team, tip, failed=g7_failed(rec))
    return "g7-passed"


def _require_reach_answer(ports, rec):
    if not rec.get("unplaced"):
        return
    if not (answer := rec.get("reach_answer")):
        die(ports, "G8: unplaced changes need a reach-answer before publishing", GATE)
    if "kits" in answer and rec.get("g7_second_passed") is not True:
        die(ports, "G8: g7-run --second must pass before publishing", GATE)


def publish(ports, team, rec, folder, expected, *, recheck, passed, comments, no_new_failure, clean_at=None):
    """On a refused move, release the approvals lock before the caller resets integration. clean_at, a list, receives
    what refuse_stale_checkout returns just before the move."""
    _require_reach_answer(ports, rec)
    base = team.m.get("base", "main")
    current = jin2(team.m)
    if current:
        if comments:
            ok = prove_landing(ports, team, folder, rec)
            save_record(ports, team.dir / LANDING_FILE, rec)
            if not ok:
                die(ports, "G7: Jin did not prove the publication tip", GATE)
        tip = integration_tip(ports, team, folder)
        evidence = _jin_evidence(ports, team, rec, tip, no_new_failure)
    else:
        record_publish_evidence(ports, team, rec, passed, comments, no_new_failure)
        record_g7_tested(ports, team, rec)
    with approvals_lock(ports, team):
        if recheck and (left := unapproved.unapproved_members(ports, team, rec)):
            return left, None, None
        if current:
            add_evidence(ports, team, evidence, tip)
            if integration_tip(ports, team, folder) != tip:
                die(ports, "G8: integration moved after proof; nothing published", GATE)
        attached = refuse_stale_checkout(ports, team)
        if clean_at is not None:
            clean_at.append(attached)
        try:
            target = ports.history.publish(folder, base, team.integration, expected)
        except PublishRefused as refusal:
            return [], refusal, None
    push_heads(ports, team, base, target, verify_origin=True)
    return [], None, target


def _by_hand_g7(ports, team, tip, *, failed):
    found = None if failed else by_hand_g7(ports, team, tip)
    if found is None:
        die(ports, f"G8: run g7-run at {tip} before publishing", GATE)
    if not (found["fault"] and found["file"]):
        die(
            ports,
            f"G8: the {BY_HAND_G7} evidence at {tip} must name the tool fault and the output file "
            f"(ccwuji evidence add {BY_HAND_G7} {tip} --detail <tool fault> --file <output file>); "
            f"else run g7-run at {tip} before publishing",
            GATE,
        )
    ports.emit(
        f"G8: pass from by-hand G7 evidence ({BY_HAND_G7}) at {tip}: g7-run could not run ({found['fault']}); "
        f"output {found['file']}"
    )
    return found
