def ting_tool(name: str) -> bool:
    """Whether the name is a tool of Ting's MCP server."""
    match name.split("__"):
        case ["mcp", server, _] if "ccting" in server:
            return True
    return False
