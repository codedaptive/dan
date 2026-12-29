from dan.hooks.tool_kind import CLAUDE_AGENT_TOOLS


def is_claude_agent_tool(tool_name: str) -> bool:
    """True when the agent tool name is Claude Code's, False when it is Codex's."""
    return tool_name in CLAUDE_AGENT_TOOLS
