def base_mark(entry: dict, placed: bool, answered: set[str], ran: list[dict]) -> None:
    """Mark a G7 failure the base rerun did not match with what the base showed for it, as "base": UNPLACED,
    ANSWERED, the outcome of a failed base row of its step that names no tests (HUNG when any such row timed out),
    or PARTIAL; with "base_failed" the tests the base named as failing, when it named some but not all."""
    rows = [row for row in ran if row["step"] == entry["step"]]
    named = {test for row in rows for test in row["tests"]}
    failed = [test for test in entry["tests"] if test in named]
    bare = [row["outcome"] for row in rows if not row["tests"]]
    if not placed:
        entry["base"] = "UNPLACED"
        return
    if entry["step"] in answered:
        entry["base"] = "ANSWERED"
        return
    if failed and len(failed) < len(entry["tests"]):
        entry["base_failed"] = failed
    if bare:
        entry["base"] = "HUNG" if "HUNG" in bare else bare[0]
    elif "base_failed" in entry:
        entry["base"] = "PARTIAL"
