# request_runner_restarts: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
# The entry imports this too; the line here lets scripts/interface_extract.py, which reads one file at a
# time, see the codeteam_runner_jobs.runner_jobs this file uses.
import codeteam_runner_jobs


def request_runner_restarts(team: Team, tip: str, manifests: set[Path] | None = None) -> None:
    """Ask every runner whose launchd program is team.repo's codeteam-land to restart at tip, wherever its manifest
    lives (codeteam_runner_jobs, D544), or with manifests only those whose manifest resolves to one of them; each
    restarts itself between jobs (runner_restart)."""
    request = {"requested": now(), "requested_ts": time.time(), "tip": tip}
    for manifest, command in codeteam_runner_jobs.runner_jobs(team.repo, plist_path(team).parent):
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
