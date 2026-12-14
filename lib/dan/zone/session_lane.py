"""The session's `[[lanes]]` entry in the team manifest, or the orc zone's entry made from it (session_lane)."""
from collections.abc import Mapping

from dan.model.team import Zone
from dan.zone.configured_manifest import configured_manifest


def session_lane(environ: Mapping[str, str], *, ports) -> Zone | None:
    """The `[[lanes]]` entry of the manifest CODETEAM_MANIFEST names (configured_manifest) whose owns, joined with ":",
    equal CODETEAM_OWNS; failing that, the entry whose name equals CODETEAM_SESSION. Owns comes first because a queued
    landing step carries CODETEAM_OWNS from the manifest (bin/land_v55/core/queue/unit_record_steps.py) but inherits
    the submitter's CODETEAM_SESSION, which may name another session; a session's own CODETEAM_SESSION is its lane's
    name (bin/land_v55/session/launch/write_launch_script.py).
    Failing both, on the orc session (CODETEAM_SESSION "orc"; orc has no lane entry and no CODETEAM_OWNS) of a
    manifest with a top-level `orchestrator_jin_checks` table, the orc zone's entry: name "orc", path ".", owns the
    manifest's `orchestrator_owns` (default []), jin_checks that table (the orc zone is the root zone,
    SPEC-tatertot-stage5 section 1 "An owns zone's check lists"; land's bin/land_v55/ccjin_run_args.py reads the same
    key).
    None when there is no manifest or none of these matches."""
    manifest = configured_manifest(environ, ports=ports) or {}
    lanes = manifest.get("lanes") or []
    owns = environ.get("CODETEAM_OWNS")
    session = environ.get("CODETEAM_SESSION")
    lane = (next((entry for entry in lanes if owns and ":".join(entry.get("owns") or []) == owns), None)
            or next((entry for entry in lanes if session and entry.get("name") == session), None))
    if lane is not None or session != "orc" or not isinstance(manifest.get("orchestrator_jin_checks"), dict):
        return lane
    return {"name": "orc", "path": ".", "owns": manifest.get("orchestrator_owns") or [],
            "jin_checks": manifest["orchestrator_jin_checks"]}
