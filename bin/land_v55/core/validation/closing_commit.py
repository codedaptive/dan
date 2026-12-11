# closing_commit: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def closing_commit(finding: dict, landed: dict[str, str]) -> str | None:
    # A named fix must resolve to its landing; a missing landing is not proof of closure in C.
    if finding.get("fixed_by"):
        return landed.get(finding["fixed_by"])
    if finding.get("closed_at"):
        return finding["closed_at"]
    if match := re.match(r"passes (?:in validation at C|at M) ([0-9a-fA-F]+)\b", finding.get("reason") or ""):
        return match[1]
    return None
