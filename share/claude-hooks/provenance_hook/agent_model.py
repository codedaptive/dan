import os
import re


def agent_model(agent, project):
    if not agent:
        return os.environ.get("CODETEAM_MODEL", "")
    for base in (project, os.path.expanduser(os.environ.get("CLAUDE_PROJECT_DIR", ""))):
        p = os.path.join(base, ".claude", "agents", f"{agent}.md")
        if base and os.path.exists(p):
            m = re.search(r"^model:\s*(\S+)", open(p).read(), re.M)
            if m: return m.group(1)
    return ""
