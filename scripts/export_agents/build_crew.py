"""build_crew: rules/crew.md, the table of shipped names every agent reads to know who is who."""
from export_agents.scrub_at import scrub_at

HEAD = ("# The crew\n\nWho is on this team and what each one does. A name in a message or a hand-back is one of these. "
        "Sessions are standing; subagents and leaves are started for one job and hand back once.\n\n"
        "| Name | Agent | Kind | Does |\n|---|---|---|---|\n")


def build_crew(roles: list[dict], names: dict[str, str], personas: dict[str, str | None]) -> tuple[dict, list[str]]:
    """Returns ({"rules/crew.md": (text, the role files read)}, drop notes): one row per role, its shipped name, its
    agent (`<role>-1..N` for a ladder), its kind and its scrubbed `crew` line (the description when it has none)."""
    rows, notes = [], []
    for role in roles:
        key = "crew" if "crew" in role["meta"] else "description"
        does, found = scrub_at(role["meta"][key], personas, role["path"], role["lines"][key])
        notes += found
        agent = f"{role['role']}-1..{len(role['names'])}" if role["names"][0][0] else role["role"]
        rows.append(f"| {names[role['base']]} | `{agent}` | {role['kind']} | {does.strip().replace('{N}', 'N')} |")
    return {"rules/crew.md": (HEAD + "\n".join(rows) + "\n", [role["path"] for role in roles])}, notes
