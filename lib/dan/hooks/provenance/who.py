from dan.hooks.provenance.agent_model import agent_model
from dan.hooks.provenance.transcript_model import transcript_model
from dan.paths.env_name import env_name


def who(ctx, d, agent, project):
    return {"agent": agent or ctx.env.get(env_name("CODETEAM_SESSION"), "session"),
            "model": transcript_model(ctx, d) or agent_model(ctx, agent, project),
            "effort": (d.get("effort") or {}).get("level", "")}
