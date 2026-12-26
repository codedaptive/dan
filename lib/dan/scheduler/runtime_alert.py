"""Runtime.alert: Bob told of an agent blocked in its pane, or working with a prompt that never started a turn;
the orchestrator too unless it is that session."""
from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED


def alert(self, s: Session, mins, st, why="blocked"):
    st.setdefault(s.key, {})["alerted"] = True
    if why == "working":
        title = f"codeteam {self.team.product}: {s.display} stuck working"
        text = (f"{s.display} has shown working for {mins} min with a delivered prompt that never started a turn; "
                "its mail waits.")
    else:
        title = f"codeteam {self.team.product}: {s.display} blocked"
        text = f"{s.display} has been blocked for {mins} min (a question or permission dialog in its pane)."
    self.herdr.notify(title, text)
    if s.key != "orc":
        self.store.add("general", NEW_STORED.sender, "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc",
                       text + f" Look at it with: herdr agent read {s.agent} (HERDR_SESSION={self.team.herdr_session}).")
    self.log(f"alert: {text}")
