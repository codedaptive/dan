"""Runtime.screen: a session's visible screen as plain text."""
from dan.model.errors import TerminalError
from dan.model.team import Session

from .recorded_address import recorded_address


def screen(self, s: Session, rec: dict | None = None) -> str | None:
    """The screen of the terminal at the seat's live recorded address (rec, else the saved record), or None when
    there is none or it can't be read."""
    address = recorded_address(self.team.load_state().get(s.key, {}) if rec is None else rec)
    if self.terminals is None or address is None:
        return None
    try:
        return self.terminals.read(address)
    except TerminalError:
        return None
