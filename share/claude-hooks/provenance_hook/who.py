import os

from provenance_hook.agent_model import agent_model
from provenance_hook.transcript_model import transcript_model


def who(d, agent, project):
    return {"agent": agent or os.environ.get("CODETEAM_SESSION", "session"),
            "model": transcript_model(d) or agent_model(agent, project),
            "effort": (d.get("effort") or {}).get("level", "")}
