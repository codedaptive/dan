"""Select the job's own team, independently of the runner's environment."""
from dan.manifest.landing import jin2
from dan.manifest.reader import uses_jin


def job_jin(ports, job: dict) -> int:
    # Once prove has started, changes to the manifest must not change how we read its output.
    if job.get("state") == "running" and job.get("jin2"):
        return 2
    path = (job.get("env") or {}).get("CODETEAM_MANIFEST")
    if not path:
        return 0
    try:
        team = ports.files.read_manifest(ports.expand(path), binary=True)
    except (OSError, ValueError):
        return 0
    if not isinstance(team.get("land"), dict):
        return 0
    return 2 if jin2(team) else int(uses_jin(team))
