"""Runtime.leave_view: one key of the walk from a subagent's view back to the session's main conversation."""
from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.errors import HerdrError
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED

from .constants import WALK_KEY_CAP
from .screen_for_seat import screen_for_seat


def leave_view(self, s: Session, text: str, st) -> None:
    rec = st.setdefault(s.key, {})
    if rec.get("walk_keys", 0) >= WALK_KEY_CAP:
        if not rec.get("walk_capped"):
            rec["walk_capped"] = True
            _raise_stuck(self, s, rec["view"])
        return
    key = screen_for_seat(self, s).view_key(text)
    if key is None:
        return
    try:
        self.herdr.agent_send_keys(s.agent, key)
    except HerdrError as e:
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
        self.store.add("general", NEW_STORED.sender, "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc", text)
    self.log(f"walk capped: {text}")
