"""Select the job's own team, independently of the runner's environment."""
from dan.manifest.reader import uses_jin


def job_jin(ports, job: dict) -> bool:
    if job.get("kind") == "slot":
        return job.get("tool") == "ccjin"
    # Once prove has started, changes to the manifest must not change how we read its output.
    if job.get("state") == "running" and job.get("jin2"):
        return True
    path = (job.get("env") or {}).get("CODETEAM_MANIFEST")
    if not path:
        return False
    try:
        team = ports.files.read_manifest(ports.expand(path), binary=True)
    except (OSError, ValueError):
        return False
    if not isinstance(team.get("land"), dict):
        return False
    return uses_jin(team)
