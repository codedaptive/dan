from dan.model.errors import HerdrError


def _read_observation(self, panes, sessions):
    out = {}
    rename = None
    for s in sessions:
        p = panes.get(s.agent)
        if p is None:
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


def observe(self, ws: str) -> dict[str, tuple]:
    self.obs_at = self.clock.monotonic()
    panes = self.panes_by_label(ws)
    sessions = self.team.sessions()
    adopted = {}
    for s in sessions:
        if s.agent not in panes and (legacy := self.legacy_pane(s, panes)) is not None:
            adopted[s.agent] = legacy
    out, rename = self._read_observation(panes, sessions)
    if rename is not None:
        s, pane = rename
        try:
            self.herdr.agent_rename(pane, s.agent)
        except HerdrError as e:
            self.log(f"rename {s.key}: {e}")
    if rename is not None or adopted:
        self.obs_at = self.clock.monotonic()
        out, _ = self._read_observation(adopted | self.panes_by_label(ws), sessions)
    return out
