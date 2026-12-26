"""Select the job's own team, independently of the runner's environment."""
from dan.manifest.reader import uses_jin
from dan.paths.env_name import env_name


def job_uses_jin(ports, job: dict) -> bool:
    if job.get("kind") == "slot":
        return job.get("tool") == "ccjin"
    if job.get("state") == "running" and "jin2" in job:
        return bool(job["jin2"])
    path = (job.get("env") or {}).get(env_name("CODETEAM_MANIFEST"))
    if not path:
        return False
    try:
        team = ports.files.read_manifest(ports.expand(path), binary=True)
    except (OSError, ValueError):
        return False
    if not isinstance(team.get("land"), dict):
        return False
    return uses_jin(team)
