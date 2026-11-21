"""Runtime.screen: a session's visible screen with its colours."""
from ..herdr import HerdrError
from ..team import Session


def screen(self, s: Session):
    """The session's visible screen with its colours, or None if herdr can't read it."""
    try:
        return self.herdr.agent_screen(s.agent)
    except (HerdrError, AttributeError):
        return None
