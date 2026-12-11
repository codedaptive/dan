# manifest_team: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def manifest_team(team: Team, manifest: Path, tip: str) -> Team | None:
    """The Team of a manifest a runner job or a loop names, wherever it lives; None after a promote_note when it cannot
    be read, since the base has already moved."""
    try:
        return Team(manifest, create=False)
    except (OSError, ValueError, KeyError) as ex:
        promote_note(team, f"{manifest} not restarted at {tip[:10]}: its manifest cannot be read: "
                           f"{type(ex).__name__}: {ex}")
        return None
