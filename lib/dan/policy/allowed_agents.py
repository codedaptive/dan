"""The agents an agent file's role may start: its Agent(...) allow-list."""
import re

_AGENT_LIST = re.compile(r"(?<!\w)Agent\(([^)]*)\)")


def allowed_agents(text: str) -> list[str]:
    """The names in Agent(...) on the tools line of the front matter (between the first two `---` lines), in
    order, stripped, empties dropped. [] when there is no front matter, no tools line, or a bare Agent."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return []
    for line in lines[1:]:
        if line.strip() == "---":
            return []
        if line.startswith("tools:"):
            found = _AGENT_LIST.search(line)
            return [n.strip() for n in found.group(1).split(",") if n.strip()] if found else []
    return []
