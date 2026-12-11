# keep_recheck_logs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

RECHECK_LOGS_KEPT = 60


def keep_recheck_logs(team: Team, M: str, results: list[dict]) -> None:
    """Save each failed step's (step_failed) whole output to land/recheck-logs/ and name its failing tests:
    zone-tool's records in land/itest are per scope and the next recheck overwrites them (moot #3934,
    2026-11-12: a Mootx01-App failure at 730921fee0 reached the finding with no test name and no log). Drops "text"
    from every result."""
    folder = team.dir / "recheck-logs"
    for result in results:
        text = result.pop("text", None)
        if not step_failed(result["outcome"]) or text is None:
            continue
        result["failing"] = failing_test_names(text)[:20]
        try:
            folder.mkdir(exist_ok=True)
            path = folder / f"{M[:10]}-{re.sub(r'[^A-Za-z0-9._-]+', '-', result['name']).strip('-')}.log"
            path.write_text(text)
            result["log"] = str(path)
        except OSError as ex:  # A full disk must not lose the recheck's result.
            result["log_error"] = f"{type(ex).__name__}: {ex}"
    try:
        logs = sorted(folder.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
        for old in logs[RECHECK_LOGS_KEPT:]:
            old.unlink()
    except OSError:
        pass
