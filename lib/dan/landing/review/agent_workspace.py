import re


def agent_workspace(workspace: object) -> bool:
    return isinstance(workspace, str) and re.fullmatch(r"rwt-agent-[0-9a-f]+", workspace) is not None
