# designer_session: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def designer_session(team) -> str:
    """The team's first designer, who reviews a follow-up's report; the orchestrator when there is none (R-35)."""
    return next((a["name"] for a in team.m.get("assistants") or [] if a.get("role") == "designer"),
                team.c("orchestrator", "orc"))
