"""Runtime.leave_view: one key of the walk from a subagent's view back to the session's main conversation."""
from dan.manifest.seats import seat_name
from dan.model.errors import TerminalError
from dan.model.team import Session

from .constants import WALK_KEY_CAP
from .recorded_address import recorded_address


def leave_view(self, s: Session, text: str, st) -> None:
    """Sends the next key of the walk back to `main` through the agent list (screen.view_key), or nothing when
    the list has no `main` row. One key a tick: the next screen read says where the keyboard went. Keys sent are
    counted per view episode (walk_keys; a send that raises TerminalError is not counted); once WALK_KEY_CAP have
    gone, no more are sent and the stuck walk is raised once: a NOTE to the orchestrator, or a herdr
    notification to Bob when the session is the orchestrator. The walk and the raise are each said once in the
    log per view episode (screen_hold clears view_left, walk_keys and walk_capped when a read shows no view; the
    tick clears them while the session is absent)."""
    rec = st.setdefault(s.key, {})
    if rec.get("walk_keys", 0) >= WALK_KEY_CAP:
        if not rec.get("walk_capped"):
            rec["walk_capped"] = True
            _raise_stuck(self, s, rec["view"])
        return
    key = self.ports.screen.view_key(text)
    if key is None:
        return
    try:
        self.terminals.keys(recorded_address(rec), [key])
    except TerminalError as e:
        self.log(f"{s.display}: {key!r} toward its main conversation: {e}")
        return
    rec["walk_keys"] = rec.get("walk_keys", 0) + 1
    if not rec.get("view_left"):
        self.log(f"{s.display}: walking its pane back to its main conversation through the agent list")
    rec["view_left"] = True


def _raise_stuck(self, s: Session, view) -> None:
    text = (f"{s.display}'s pane still shows {view}'s view after {WALK_KEY_CAP} keys toward its main "
            f"conversation. codeteam sends it no more keys until the view goes, and its mail waits. Look at it "
            f"with: herdr agent read {s.agent} (HERDR_SESSION={self.team.herdr_session}).")
    if s.key == "orc":
        self.herdr.notify(f"codeteam {self.team.product}: {s.display} stuck in {view}'s view", text)
    else:
        self.store.add("general", "codeteam", "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc", text)
    self.log(f"walk capped: {text}")
