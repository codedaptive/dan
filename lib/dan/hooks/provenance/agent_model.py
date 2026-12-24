import os
import re

from dan.paths.env_name import env_name


def agent_model(ctx, agent, project):
    if not agent:
        return ctx.env.get(env_name("CODETEAM_MODEL"), "")
    for base in (project, ctx.expand(ctx.env.get("CLAUDE_PROJECT_DIR", ""))):
        p = os.path.join(base, ".claude", "agents", f"{agent}.md")
        if base and ctx.ports.files.exists(p):
            m = re.search(r"^model:\s*(\S+)", ctx.ports.files.read_text(p), re.M)
            if m: return m.group(1)
    return ""
