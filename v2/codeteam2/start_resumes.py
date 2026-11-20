"""Whether a session's start resumes its recorded conversation."""
from collections.abc import Mapping


def start_resumes(rec: Mapping, cfg: Mapping) -> bool:
    """True when the session has a recorded conversation and either the team resumes (`resume` in the manifest)
    or the missing-agent check asked for one resume (agents_resume)."""
    return bool(rec.get("sid") and (cfg.get("resume") or rec.get("agents_resume")))
