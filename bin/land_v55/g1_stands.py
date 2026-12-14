from __future__ import annotations

host: object


def g1_stands(team: Team, rec: dict, result, touched: list[str] | None = None,
              before: dict[str, str] | None = None) -> bool:
    """After a clean move, keep checks proven now or proven before and untouched by the overlap."""
    if not (host.runs_ccjin(team) and result.status == "moved" and not result.conflicts):
        return False
    after = host.ccjin_unit_status(team, rec["tree"])
    if not after:
        return False
    untouched = _untouched(rec["tree"], touched) if touched is not None else set()
    stands = True
    for check, verdict in after.items():
        if verdict == "proven" or (before is not None and before.get(check) == "proven" and check in untouched):
            print(f"receipt stands: {check}")
        else:
            print(f"runs again: {check}")
            stands = False
    return stands


def _untouched(tree: str, touched: list[str]) -> set[str]:
    ccjin = host.find_tool("ccjin")[0]
    if not ccjin:
        return set()
    checks = host.ccjin_answer(ccjin, ["checks", "--json"], host.Path(tree), dict(host.os.environ))
    return {check["id"] for check in checks or []
            if isinstance(check, dict) and check.get("id") and isinstance(check.get("covers"), list)
            and (not touched or not host.in_cover(check["covers"], touched))}
