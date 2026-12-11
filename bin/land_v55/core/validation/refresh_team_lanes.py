# refresh_team_lanes: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def refresh_team_lanes(team: Team, files: list[str], tip: str) -> None:
    """A changed manifest in this checkout's teams/ refreshes its team's team.json lanes, which the zone guard reads
    (Q-live-walls, D492). The base has moved, so each failure, an import one too, is a NOTE."""
    try:
        import codeteam_refresh_lanes
        messages = codeteam_refresh_lanes.refresh_lanes(team.repo, files, sorted((HERE.parent / "teams").glob("*.toml")),
                                                        HERE / "codeteam")
    except Exception as ex:
        messages = [f"team.json lanes not refreshed at {tip[:10]}: {type(ex).__name__}: {ex}"]
    for msg in messages:
        promote_note(team, msg)
