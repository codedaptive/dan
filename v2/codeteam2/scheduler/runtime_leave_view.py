"""Runtime.leave_view: one key of the walk from a subagent's view back to the session's main conversation."""
from .. import screen as screen_mod
from ..herdr import HerdrError
from ..team import Session


def leave_view(self, s: Session, text: str, st) -> None:
    """Sends the next key of the walk back to `main` through the agent list (screen.view_key), or nothing when
    the list has no `main` row. One key a tick: the next screen read says where the keyboard went. Said once in
    the log per view episode (screen_hold clears view_left when a read shows no view; the tick
    clears it while the session is absent)."""
    key = screen_mod.view_key(text)
    if key is None:
        return
    rec = st.setdefault(s.key, {})
    try:
        self.herdr.agent_send_keys(s.agent, key)
    except HerdrError as e:
        self.log(f"{s.display}: {key!r} toward its main conversation: {e}")
        return
    if not rec.get("view_left"):
        self.log(f"{s.display}: walking its pane back to its main conversation through the agent list")
    rec["view_left"] = True
