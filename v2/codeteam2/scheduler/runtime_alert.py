"""Runtime.starve and Runtime.alert: the orchestrator told of a lane starved of a slot or a blocked agent."""
from ..team import Session


def starve(self, s: Session, mins, holders, st):
    """Tell the orchestrator, once per wait, that s waits behind lanes whose exits are cancelled for background
    work (DECISIONS 550)."""
    st.setdefault(s.key, {})["starve_alerted"] = True
    names = ", ".join(self.team.session(k).display for k in holders)
    text = (f"{s.display} has waited {mins} min for one of the {self.team.cap} lane slots. The swap could not free "
            f"one: each /exit of {names} was cancelled for background work still running in its session. If that "
            f"work is stale (a stuck command, a finished lead's shell), have the lane stop it; {s.display} then "
            f"takes the next slot the swap frees.")
    self.store.add("general", "codeteam", "NOTE", self.team.t.orc_name(), "orc", text)
    self.log(f"starve: {text}")


def alert(self, s: Session, mins, st):
    st.setdefault(s.key, {})["alerted"] = True
    text = f"{s.display} has been blocked for {mins} min (a question or permission dialog in its pane)."
    self.herdr.notify(f"codeteam {self.team.product}: {s.display} blocked", text)
    if s.key != "orc":
        self.store.add("general", "codeteam", "NOTE", self.team.t.orc_name(), "orc",
                       text + f" Look at it with: herdr agent read {s.agent} (HERDR_SESSION={self.team.herdr_session}).")
    self.log(f"alert: {text}")
