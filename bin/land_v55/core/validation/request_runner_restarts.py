# request_runner_restarts: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def request_runner_restarts(team: Team, tip: str, manifests: set[Path] | None = None) -> None:
    """Ask every runner whose launchd program is team.repo's codeteam-land to restart at tip, wherever its manifest
    lives (D544), or with manifests only those whose manifest resolves to one of them; each
    restarts itself between jobs (runner_restart)."""
    request = {"requested": now(), "requested_ts": time.time(), "tip": tip}
    for manifest, command in runner_jobs(team.repo, plist_path(team).parent):
        if manifests is not None and manifest.resolve() not in manifests:
            continue
        target = manifest_team(team, manifest, tip)
        if target is None:
            continue
        directory = target.dir / "restart"
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / f"{command}.json"
        # Readers see a whole request even when they finish a job during this write.
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(request) + "\n")
        temporary.replace(path)
