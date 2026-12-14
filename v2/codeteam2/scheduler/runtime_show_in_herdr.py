"""Runtime.show_in_herdr: each pane's mail and hold shown in herdr's sidebar."""
from dan.model.errors import HerdrError


def show_in_herdr(self, obs, waiting_n, st):
    """herdr's sidebar shows each pane as `Coord-alpha` with its waiting mail (waiting_n: key -> count of
    queued and held messages) and why it is held ("agent view" while its pane shows a subagent's view,
    "typing" while its input box holds unsent text; tick clears both while the session is not running),
    so a person attached to herdr sees the team as codeteam sees it. Only sent when it changes."""
    for s in self.team.sessions():
        pane = obs.get(s.key, (None, None))[1]
        if not pane:
            continue
        n = waiting_n.get(s.key, 0)
        rec = st.setdefault(s.key, {})
        held = "agent view" if rec.get("view_since") else "typing" if rec.get("draft_since") else ""
        want = f"{s.display}|{n}|{held}"
        if rec.get("shown") == want and rec.get("shown_pane") == pane:
            continue
        try:
            self.herdr.pane_metadata(pane, "codeteam2", display=s.display, tokens={"mail": n or "", "hold": held})
            rec.update({"shown": want, "shown_pane": pane})
        except HerdrError as e:
            self.log(f"metadata {s.display}: {e}")
