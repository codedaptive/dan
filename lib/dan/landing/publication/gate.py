"""One evidence decision and one approvals critical section per publication."""

import dan.landing.landing.unapproved as unapproved
from dan.landing.checks.proof import gate, proven, result_ids
from dan.landing.land_files import LANDING_FILE
from dan.landing.moves.locks import approvals_lock
from dan.landing.publication.journal import record_g7_tested
from dan.landing.records.evidence import (
    add_evidence,
    integration_proven,
    record_publish_evidence,
)
from dan.landing.shared.commands import GATE, die, out
from dan.landing.shared.records import save_record
from dan.manifest.landing import jin2
from dan.model.errors import PublishRefused


def integration_tip(ports, team, folder):
    tip = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    if not tip or out(ports, folder, "rev-parse", "HEAD") != tip:
        die(ports, "G7: integration and its worktree disagree; nothing published", GATE)
    return tip


def prove_tip(ports, team, folder, rec):
    """Pin a successful G7 to integration, including a docs stamp made after G6."""
    tip = integration_tip(ports, team, folder)
    answer = gate(ports, team, folder, timing=("G7", tip, rec.get("zone", "orc")))
    # Only a completed run at the unchanged tip may support either verdict.
    rec.pop("g7_tested", None)
    rec["result_ids"] = []
    if answer["exit"] not in (0, 1) or tip != integration_tip(ports, team, folder):
        return False
    rec["result_ids"] = result_ids(answer)
    if not answer["exit"]:
        rec["g7_tested"] = tip
        return True
    return False


def publish(ports, team, rec, folder, expected, *, recheck, passed, comments, no_new_failure):
    """On a refused move, release the approvals lock before the caller resets integration."""
    base = team.m.get("base", "main")
    current = jin2(team.m)
    if current:
        if comments:
            ok = prove_tip(ports, team, folder, rec)
            save_record(ports, team.dir / LANDING_FILE, rec)
            if not ok:
                die(ports, "G7: Jin did not prove the publication tip", GATE)
        tip = integration_tip(ports, team, folder)
        if rec.get("g7_tested") != tip or "result_ids" not in rec:
            die(ports, f"G8: run g7-run at {tip} before publishing", GATE)
    else:
        integration_proven(ports, team, rec, folder)
        record_publish_evidence(ports, team, rec, passed, comments, no_new_failure)
        record_g7_tested(ports, team, rec)
    with approvals_lock(ports, team):
        if recheck and (left := unapproved.unapproved_members(ports, team, rec)):
            return left, None, None
        if current:
            answer = proven(ports, team, folder, tip)
            if answer["exit"]:
                die(ports, f"G8: Jin has no proof for {tip}; nothing published", GATE)
            rec["result_ids"] = result_ids(answer)
            save_record(ports, team.dir / LANDING_FILE, rec)
            add_evidence(ports, team, "ccjin-proven", tip)
        if current and integration_tip(ports, team, folder) != tip:
            die(ports, "G8: integration moved after proof; nothing published", GATE)
        try:
            return [], None, ports.history.publish(folder, base, team.integration, expected)
        except PublishRefused as refusal:
            return [], refusal, None
