def tool_check_refusal(head: str, row: dict | None, rows: list[dict]) -> str:
    if row and (crates := row.get("did_not_build")):
        return (f"tool-check could not run on its last commit's tree {head}: exit {row.get('exit')}; "
                f"did not build: {', '.join(crates)} (tool fault, not the request's lines); "
                "the same tree gives the same answer, so tool-check again only once the tree builds "
                "(its zone or its landing set's merge must bring the fix)")
    reason = f"no passing tool-check on its last commit's tree {head}: "
    if row is not None:
        return f"{reason}exit {row.get('exit')}"
    reason += "no record for this tree"
    if not rows:
        return reason
    latest = rows[-1]
    return (f"{reason}; newest record: tree {latest.get('tree')}, exit {latest.get('exit')}, "
            f"folder {latest.get('folder', 'not recorded')}")
