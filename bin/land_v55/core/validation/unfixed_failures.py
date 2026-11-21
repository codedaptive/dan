# unfixed_failures: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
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
