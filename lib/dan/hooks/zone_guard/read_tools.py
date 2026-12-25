"""The Director's read set: the built-in tools it may use by name, and the test for Ting's tools. One concept, so the
two names share this file."""

READ_TOOLS = ("Read", "Glob", "Grep", "ToolSearch", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet")


def ting_tool(name: str) -> bool:
    """Whether the name is a tool of Ting's MCP server."""
    match name.split("__"):
        case ["mcp", server, _] if "ccting" in server:
            return True
    return False
