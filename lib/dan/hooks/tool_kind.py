CLAUDE_AGENT_TOOLS = ("Agent", "Task")

_KINDS = {
    "Bash": "shell",
    "Edit": "write",
    "Write": "write",
    "MultiEdit": "write",
    "NotebookEdit": "write",
    "apply_patch": "patch",
    **dict.fromkeys(CLAUDE_AGENT_TOOLS, "agent"),
    "spawn_agent": "agent",
    "collaborationspawn_agent": "agent",
}


def tool_kind(name) -> str | None:
    """"shell", "write", "patch" or "agent" for a tool name Claude Code or Codex sends a hook, else None."""
    return _KINDS.get(name) if isinstance(name, str) else None
