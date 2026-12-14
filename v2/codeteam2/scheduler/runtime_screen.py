"""Runtime.screen: a session's visible screen with its colours."""
from dan.model.errors import HerdrError
from dan.model.team import Session


def screen(self, s: Session):
    """The session's visible screen with its colours, or None if herdr can't read it."""
    try:
        return self.herdr.agent_screen(s.agent)
    except (HerdrError, AttributeError):
        return None
