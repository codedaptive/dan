"""Runtime.observe: one read of the team's agents in herdr."""

from dan.model.errors import HerdrError


def _read_observation(self, ws):
    panes = self.panes_by_label(ws)
    out = {}
    rename = None
    for s in self.team.sessions():
        p = panes.get(s.agent)
        if not p:
            out[s.key] = ("absent", None, None)
            continue
        if "agent_status" in p and "agent" not in p:
            out[s.key] = ("absent", p["pane_id"], None)
            continue
        try:
            a = self.herdr.agent_get(p["pane_id"])
        except HerdrError as e:
            if e.code != "agent_not_found":
                raise
            out[s.key] = ("absent", p["pane_id"], None)
            continue
        if rename is None and a.get("name") != s.agent:
            rename = (s, p["pane_id"])
        out[s.key] = (a.get("agent_status", "unknown"), p["pane_id"], a.get("state_change_seq"),
                      a.get("completion_seq"), a.get("terminal_id") or p.get("terminal_id"))
    return out, rename


def observe(self, ws):
    """Read only this team's labelled agents, rereading after at most one rename.

    Map keys to (status, pane, state_change_seq, completion_seq, terminal_id), or
    ("absent", pane_or_none, None). obs_at precedes the final pane and agent reads.
    """
    self.obs_at = self.clock.monotonic()
    out, rename = self._read_observation(ws)
    if rename is not None:
        s, pane = rename
        try:
            self.herdr.agent_rename(pane, s.agent)
        except HerdrError as e:
            self.log(f"rename {s.key}: {e}")
        self.obs_at = self.clock.monotonic()
        out, _ = self._read_observation(ws)
    return out
