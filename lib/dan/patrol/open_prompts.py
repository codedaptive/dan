from typing import TYPE_CHECKING

from dan.policy.permission_wait import PERMISSION_NO_S

if TYPE_CHECKING:
    from dan.team.team import Team


def open_prompts(team: "Team", status: dict, st: dict, now: float) -> list[str]:
    lines = []
    for session in team.sessions():
        if status.get(session.key) == "absent":
            continue
        first_seen = (st.get(session.key) or {}).get("prompt_first_seen")
        if first_seen is not None and now - first_seen > PERMISSION_NO_S:
            lines.append(f"PERMISSION PROMPT: {session.display} has had a permission prompt open "
                         f"{int((now - first_seen) / 60)} min")
    return lines
