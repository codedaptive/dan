def is_claude_agent_tool(tool_name: str) -> bool:
    """True when the agent tool name is Claude Code's, False when it is Codex's."""
    return tool_name in ("Agent", "Task")
