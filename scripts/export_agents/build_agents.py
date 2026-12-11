"""build_agents: the shipped agent files for a set of roles, in the shape the catalog's generate.py writes them."""
from export_agents.agent_tools import agent_tools
from export_agents.scrub_at import scrub_at
from export_agents.session_skills import session_skills


def build_agents(roles: list[dict], ctx: dict) -> tuple[dict[str, tuple[str, list[str]]], list[str]]:
    """Returns ({"<ctx folder>/<agent>.md": (text, catalog sources)}, drop notes). The description and body are
    scrubbed (an empty description becomes "<Shipped name>."); a ladder's `{N}` becomes the try number; the front
    matter is built after the scrub, never scrubbed. ctx: personas, names (agent -> shipped name), agents (names
    Agent(...) may keep), models, product (product.toml), skills (shipped skill -> scrubbed SKILL.md), skill_sources,
    server, generated (the last front-matter line), folder."""
    files, notes = {}, []
    for role in roles:
        meta, source = role["meta"], role["path"]
        desc, found = scrub_at(meta["description"], ctx["personas"], source, role["lines"]["description"])
        body, more = scrub_at(role["body"], ctx["personas"], source, role["body_line"])
        notes += found + more
        desc = desc.strip() or f"{ctx['names'][role['base']]}."
        skills = [s for s in _role_skills(role, ctx["product"]) if s in ctx["skills"]]
        tools = agent_tools(role, skills, ctx)
        session = role["kind"] in ("session", "both")
        if session:
            tail, demand = session_skills(skills, ctx["skills"])
            body = body.rstrip() + tail
            if demand and "Skill" not in tools:
                tools += ", Skill"
        sources = [source] + [ctx["skill_sources"][s] for s in skills]
        for i, name in role["names"]:
            model = ctx["models"][name]
            front = [f"name: {name}", f"description: >-\n  {_try(desc, i)}", f"tools: {tools}",
                     f"model: {model['model']}", f"effort: {model['effort']}"]
            if not session:
                front.append(f"skills: [{', '.join(skills)}]")
            if "Agent(" in tools:
                front.append("experimental:\n  cacheTtl: 1h")
            if role["kind"] == "leaf":
                front.append("omitClaudeMd: true")
            front.append(ctx["generated"])
            files[f"{ctx['folder']}/{name}.md"] = ("---\n" + "\n".join(front) + "\n---\n\n" + _try(body, i), sources)
    return files, notes


def _role_skills(role: dict, product: dict) -> list[str]:
    """The role file's skills, then the product's [skills] extras for the role (a -fold role's, else its base's)."""
    extras = product.get("skills", {})
    own = [s.strip() for s in role["meta"]["skills"].strip("[]").split(",") if s.strip()]
    return list(dict.fromkeys(own + extras.get(role["role"], extras.get(role["base"], []))))


def _try(text: str, i: int) -> str:
    """A ladder try's text: `{N}` becomes the try number; a role with no ladder (try 0) is left as it is."""
    return text.replace("{N}", str(i)) if i else text
