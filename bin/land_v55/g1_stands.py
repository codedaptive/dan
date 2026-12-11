from __future__ import annotations

host: object


def g1_stands(team: Team, rec: dict, result) -> bool:
    """Whether the request's G1 receipts stand after its join rebased (SPEC v5.5 §1 principle 8, §5 step 2): on a team
    that runs ccjin, a move with no conflicts whose unit checks ccjin_unit_status reads as proven on the rebased code,
    as they stand. Prints "receipt stands: <id>" for each proven check and "runs again: <id>" for each other."""
    if not (host.runs_ccjin(team) and result.status == "moved" and not result.conflicts):
        return False
    after = host.ccjin_unit_status(team, rec["tree"])
    for check, verdict in after.items():
        print(f"{'receipt stands' if verdict == 'proven' else 'runs again'}: {check}")
    return bool(after) and all(verdict == "proven" for verdict in after.values())
