"""One evidence decision and one approvals critical section per publication."""

import dan.landing.landing.unapproved as unapproved
from dan.landing.checks.proof import gate, result_ids
from dan.landing.land_files import LANDING_FILE
from dan.landing.landing.membership import landing_members
from dan.landing.moves.locks import approvals_lock
from dan.landing.publication.covered_orders import covered_orders
from dan.landing.publication.journal import record_g7_tested
from dan.landing.records.evidence import (
    add_evidence,
    record_publish_evidence,
)
from dan.landing.records.policy_shadow import policy_shadow
from dan.landing.records.record_integration_result import record_integration_result
from dan.landing.records.record_orders import record_orders
from dan.landing.shared.commands import GATE, die, out
from dan.landing.shared.records import save_record
from dan.manifest.landing import jin2
from dan.model.errors import JjError, PublishRefused
from dan.model.history import Refusal


def integration_tip(ports, team, folder):
    tip = out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    if not tip or out(ports, folder, "rev-parse", "HEAD") != tip:
        die(ports, "combined integration tests: integration and its worktree disagree; nothing published", GATE)
    return tip


def prove_landing(ports, team, folder, rec):
    """Pin a successful G7 to integration, including a docs stamp made after G6."""
    tip = integration_tip(ports, team, folder)
    timing = ("combined integration tests", tip, rec.get("zone", "orc"))
    answer = gate(ports, team, folder, level="rit", base=rec.get("base"), timing=timing)
    rec.pop("g7_tested", None)
    rec["result_ids"] = []
    if answer["exit"] not in (0, 1) or tip != integration_tip(ports, team, folder):
        return False
    rec["result_ids"] = result_ids(answer)
    if not answer["exit"]:
        rec["g7_tested"] = tip
        return True
    return False


def _detach_base(ports, team, base):
    repo = str(team.repo)
    try:
        if ports.git_history.symbolic_ref(repo) == f"refs/heads/{base}":
            ports.git_history.checkout(repo, "HEAD", detached=True)
    except JjError as error:
        reason = " ".join(str(error).split())
        ports.emit(f"NOTE: could not detach {repo} from {base} before publishing: {reason}", file=ports.stderr())


def _publish_shadowed(ports, team, folder, base, expected, tip, orders):
    revision = tip or out(ports, team.repo, "rev-parse", f"refs/heads/{team.integration}")
    record = policy_shadow(ports, team, "publish", base, revision, "integration", "publish", orders)
    _detach_base(ports, team, base)
    today = None
    try:
        target = ports.history.publish(folder, base, team.integration, expected)
        today = True
        return [], None, target
    except PublishRefused as refusal:
        return [], refusal, None
    except JjError as error:
        if isinstance(error.answer, dict) and error.answer.get("outcome") == Refusal.EVIDENCE_MISSING:
            today = False
        raise
    finally:
        record(today)


def publish(ports, team, rec, folder, expected, *, recheck, passed, comments, no_new_failure):
    base = team.m.get("base", "main")
    current = jin2(team.m)
    if current:
        if comments:
            ok = prove_landing(ports, team, folder, rec)
            save_record(ports, team.dir / LANDING_FILE, rec)
            if not ok:
                die(ports, "combined integration tests: Jin did not prove the publication tip", GATE)
        tip = integration_tip(ports, team, folder)
        if rec.get("g7_tested") != tip or "result_ids" not in rec:
            die(ports, f"publication: run combined-tests-run at {tip} before publishing", GATE)
    else:
        record_publish_evidence(ports, team, rec, passed, comments, no_new_failure)
        record_g7_tested(ports, team, rec)
        tip = None
    with approvals_lock(ports, team):
        if recheck and (left := unapproved.unapproved_members(ports, team, rec)):
            return left, None, None
        orders = covered_orders(ports, team, [member.get("commit") for member in landing_members(rec)])
        if current:
            add_evidence(ports, team, "ccjin-proven", tip)
            record_integration_result(ports, team, "ccjin-proven", "pass", tip)
            record_orders(ports, team, "integration", "ccjin-proven", tip, orders)
            if integration_tip(ports, team, folder) != tip:
                die(ports, "publication: integration moved after proof; nothing published", GATE)
        return _publish_shadowed(ports, team, folder, base, expected, tip, orders)
