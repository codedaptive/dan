from collections.abc import Mapping

from dan.model.team import Session


def tab_of(
    session: Session,
    assistants: Mapping[str, Mapping],
    orchestrator_display: str,
    lander: str | None,
) -> str:
    if session.key == "orc" or session.key == lander:
        return orchestrator_display
    assistant = assistants.get(session.key, {})
    if assistant.get("agent") == "director" or str(assistant.get("role", "")).lower() == "designer":
        return "direct"
    if session.kind == "lane":
        return session.key
    return "staff"
