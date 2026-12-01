from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def finding_receipt(team: Team, a) -> dict:
    """The receipt field a new finding's row carries (SPEC-tatertot-stage5 §5.3), only on a team that runs ccjin
    (runs_ccjin): {"receipt": a.receipt} (a receipt id, none when no run shows the fault, or None when --receipt was
    not given); a code-wrong finding (`Reason: code-wrong` in a.what) with no --receipt is refused, exit 5. Any other
    team: {}, so its row is as before. An in-process caller's namespace without a receipt attribute counts as not
    given."""
    if not host.runs_ccjin(team):
        return {}
    receipt = getattr(a, "receipt", None)
    if receipt is None and host.re.search(r"Reason:\s*code-wrong\b", a.what or ""):
        host.die("finding: a Reason: code-wrong finding needs --receipt <id> (the receipt that shows the fault) or "
                 "--receipt none (no run shows it)")
    return {"receipt": receipt}
