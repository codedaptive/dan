"""Runtime.alert: Bob told of an agent blocked in its pane; the orchestrator too unless it is the blocked session."""
from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED


def alert(self, s: Session, mins, st):
    st.setdefault(s.key, {})["alerted"] = True
    text = f"{s.display} has been blocked for {mins} min (a question or permission dialog in its pane)."
    self.herdr.notify(f"codeteam {self.team.product}: {s.display} blocked", text)
    if s.key != "orc":
        self.store.add("general", NEW_STORED.sender, "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                       text + f" Look at it with: herdr agent read {s.agent} (HERDR_SESSION={self.team.herdr_session}).")
    self.log(f"alert: {text}")
