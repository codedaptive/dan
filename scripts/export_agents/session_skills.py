"""session_skills: the skills text built into a session's agent file (a session started with --agent does not
preload `skills:`), as the catalog's generate.py builds it."""
from export_agents.front_matter import front_matter


def session_skills(skills: list[str], texts: dict[str, str]) -> tuple[str, bool]:
    """Returns (the text to append after the role body, whether any skill is load-on-demand). Skills marked
    `load: demand` are listed with their description; every other one has its body built in. texts holds each
    skill's scrubbed SKILL.md."""
    parsed = {s: front_matter(texts[s]) for s in skills}
    always = [s for s in skills if parsed[s][0].get("load", "always") != "demand"]
    demand = [s for s in skills if s not in always]
    text = ("\n\n---\n\n<!-- Skills built in by scripts/export-agents (a session started with --agent does not preload "
            "skills:): " + ", ".join(always) + ". Edit the skill files, not this. -->\n\n"
            + "\n\n".join(parsed[s][2].strip() for s in always) + "\n")
    if demand:
        text += ("\n## Skills you load when you need them (Skill tool)\n\n"
                 + "\n".join(f"- `{s}`: {parsed[s][0]['description']}" for s in demand) + "\n")
    return text, bool(demand)
