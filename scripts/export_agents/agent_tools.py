"""agent_tools: one shipped agent's `tools:` line, built as the catalog's generate.py builds it."""
import re


def agent_tools(role: dict, skills: list[str], ctx: dict) -> str:
    """Agent(...) keeps only names in ctx["agents"] (and goes when none is left); the product's [tools] extras for the
    role are added; code-index, preloaded or named on demand, gives the code-index server; memory tool names fold into
    the memory server's name (ctx["server"]), which is added with ToolSearch."""
    def keep(m: re.Match) -> str:
        kept = [x.strip() for x in m.group(1).split(",") if x.strip() in ctx["agents"]]
        return f"Agent({', '.join(kept)})" if kept else ""

    tools = re.sub(r"Agent\(([^)]*)\)", keep, role["meta"]["tools"])
    extra = ctx["product"].get("tools", {})
    tools += ", " + extra.get(role["role"], extra.get(role["base"], ""))
    on_demand = re.search(r"Load these with the Skill tool[^\n]*", role["body"])
    if "code-index" in skills or (on_demand and "`code-index`" in on_demand.group(0)):
        tools += ", mcp__ccting"
    server = ctx["server"]
    have = [x.strip() for x in tools.split(",") if x.strip() and not (server and x.strip().startswith(server + "__"))]
    have += [t for t in (server, "ToolSearch") if t and t not in have]
    return ", ".join(have)
