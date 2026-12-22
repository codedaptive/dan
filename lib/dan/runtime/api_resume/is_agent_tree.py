from pathlib import Path


def is_agent_tree(path: str, branch: str = "") -> bool:
    name = Path(path).name
    if name.startswith("agent-") and name != "agent-":
        return True
    request = branch.rsplit("/", 1)[-1]
    return branch.startswith("req/") and request.startswith("rwt-agent-") and request != "rwt-agent-"
