from dan.model.team import Session
from dan.team.team_launch_line import launch_line


def launch_refusal(self, s: Session, resume_sid: str | None = None) -> str | None:
    _, _, _, refusal = launch_line(self, s, resume_sid, lambda: "pending")
    return str(refusal) if refusal else None
