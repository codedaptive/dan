"""Runtime.alert: Bob told of a blocked agent; the orchestrator too unless it is the blocked session."""
from dan.manifest.seats import seat_name
from dan.model.errors import TerminalError
from dan.model.team import Session

from .recorded_address import recorded_address


def alert(self, s: Session, mins, st):
    rec = st.setdefault(s.key, {})
    rec["alerted"] = True
    kind = _blocked_kind(self, s, recorded_address(rec))
    text = f"{s.display} has been blocked for {mins} min{f' ({kind})' if kind else ''}."
    self.herdr.notify(f"codeteam {self.team.product}: {s.display} blocked", text)
    if s.key != "orc":
        self.store.add("general", "codeteam", "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc", text)
    self.log(f"alert: {text}")


def _blocked_kind(self, s: Session, address: str | None) -> str | None:
    if not address:
        return None
    try:
        status = self.terminals.get(address).status
    except TerminalError as e:
        self.log(f"alert {s.display}: {e}")
        return None
    return status.kind if status else None
