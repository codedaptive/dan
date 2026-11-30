"""The session's lane and the ccjin checks its manifest entry lists (lane_jin_checks)."""
from collections.abc import Mapping

from zone_tool.team_manifest import team_manifest


def lane_jin_checks(environ: Mapping[str, str]) -> tuple[str, dict[str, list[str]]] | None:
    """(name, jin_checks) of the session's lane in the manifest CODETEAM_MANIFEST names (team_manifest), when that
    `[[lanes]]` entry has a `jin_checks` table: its values are check ids, its keys the ccjin levels a run reads (unit,
    zone, validation; the integration group reads level zone, ccjin_level) and integration, which the spec's example
    also lists and only test-status's id list reads here.
    The lane is the entry whose owns, joined with ":", equal CODETEAM_OWNS; failing that, the entry whose name equals
    CODETEAM_SESSION. Owns comes first because a queued landing step carries CODETEAM_OWNS from the manifest
    (bin/land_v55/core/queue/unit_record_steps.py) but inherits the submitter's CODETEAM_SESSION, which may name
    another session; a session's own CODETEAM_SESSION is its lane's name (bin/land_v55/session/launch/
    write_launch_script.py). None when there is no manifest, no lane matches, or the lane has no jin_checks table."""
    lanes = (team_manifest(environ) or {}).get("lanes") or []
    owns = environ.get("CODETEAM_OWNS")
    session = environ.get("CODETEAM_SESSION")
    lane = (next((entry for entry in lanes if owns and ":".join(entry.get("owns") or []) == owns), None)
            or next((entry for entry in lanes if session and entry.get("name") == session), None))
    if lane is None or not isinstance(lane.get("jin_checks"), dict):
        return None
    return lane["name"], lane["jin_checks"]
