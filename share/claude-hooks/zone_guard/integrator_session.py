"""Whether this session is the integrator's, the one session that runs ccwuji's landing verbs (SPEC-branch-flow-v5.5
§11; the charter's always-true 4: only the integrator lands and publishes).

The integrator is the session whose CODETEAM_SESSION (config.LANE, this hook's own environment) names an
[[assistants]] entry with agent "integration-builder" in the team manifest (manifest_table()). A command's own
`CODETEAM_SESSION=...` prefix never reaches LANE, so it cannot make a session the integrator.
"""
from zone_guard.config import LANE
from zone_guard.manifest_table import manifest_table


def integrator_session() -> bool:
    """True when LANE is set and names the manifest's integration-builder assistant; False otherwise, including when
    the manifest is missing or unreadable or its assistants are not a list (an entry that is not a table never
    matches)."""
    if not LANE:
        return False
    assistants = manifest_table().get("assistants")
    return isinstance(assistants, list) and any(
        isinstance(a, dict) and a.get("name") == LANE and a.get("agent") == "integration-builder"
        for a in assistants)
