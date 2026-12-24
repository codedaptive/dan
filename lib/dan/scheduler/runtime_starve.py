"""Runtime.starve: the orchestrator told, once per wait, of a lane starved of a slot by cancelled exits."""
from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED


def starve(self, s: Session, mins, holders, st):
    """Tell the orchestrator, once per wait, that s waits behind lanes whose exits are cancelled or withheld for background
    work."""
    st.setdefault(s.key, {})["starve_alerted"] = True
    names = ", ".join(self.team.session(k).display for k in holders)
    text = (f"{s.display} has waited {mins} min for one of the {self.team.cap} lane slots. The swap could not free "
            f"one: each /exit of {names} was cancelled or withheld for background work still running in its session. If that "
            f"work is stale (a stuck command, a finished lead's shell), have the lane stop it; {s.display} then "
            f"takes the next slot the swap frees.")
    self.store.add("general", NEW_STORED.sender, "NOTE", seat_name(self.team.data.manifest, "orchestrator"), "orc", text)
    self.log(f"starve: {text}")
