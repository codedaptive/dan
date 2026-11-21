# bisect_landing: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def bisect_landing(team: Team, a: dict, hashes: list[str], good: set[str], bad: str) -> int:
    if bad not in hashes:
        die(f"{bad} is not a landing")
    hi = hashes.index(bad)
    lo = max((i for i, h in enumerate(hashes[:hi]) if h in good), default=-1)
    cand = list(range(lo + 1, hi + 1))  # The culprit is after the last pass and at or before bad.
    while len(cand) > 1:
        mid = cand[len(cand) // 2 - 1]
        res = check_at(team, a, hashes[mid], "validation")
        if res["result"] == "pass":
            cand = [i for i in cand if i > mid]
        elif res["result"] == "fail":
            cand = [i for i in cand if i <= mid]
        else:
            die(f"bisect stopped: {res.get('detail')}", 1)
    return cand[0]
