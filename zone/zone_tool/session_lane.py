"""The session's `[[lanes]]` entry in the team manifest (session_lane)."""
from collections.abc import Mapping

from zone_tool.team_manifest import team_manifest


def session_lane(environ: Mapping[str, str]) -> dict | None:
    """The `[[lanes]]` entry of the manifest CODETEAM_MANIFEST names (team_manifest) whose owns, joined with ":",
    equal CODETEAM_OWNS; failing that, the entry whose name equals CODETEAM_SESSION. Owns comes first because a queued
    landing step carries CODETEAM_OWNS from the manifest (bin/land_v55/core/queue/unit_record_steps.py) but inherits
    the submitter's CODETEAM_SESSION, which may name another session; a session's own CODETEAM_SESSION is its lane's
    name (bin/land_v55/session/launch/write_launch_script.py). None when there is no manifest or no lane matches."""
    lanes = (team_manifest(environ) or {}).get("lanes") or []
    owns = environ.get("CODETEAM_OWNS")
    session = environ.get("CODETEAM_SESSION")
    return (next((entry for entry in lanes if owns and ":".join(entry.get("owns") or []) == owns), None)
            or next((entry for entry in lanes if session and entry.get("name") == session), None))
