from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


class _TeamSessions:
    """Team's manifest reads per session: mode, designers, lane classes, compaction, effort, names. A base of Team (Team.py), kept in its own file to keep each small."""

    @property
    def lab(self):
        return self.mode == "lab"

    @property
    def target(self):
        """The branch lanes push up to and pull down from."""
        return self.base if self.lab else self.exchange

    def designers(self):
        return [n for n, a in self.assistants.items() if a.get("role") == "designer"]

    def spec_authors(self):
        return ["Bob", *self.designers(), self.orc_name()]

    def lane_class_of(self, lane):
        """(model, effort, coder) for a lane: its lane_class when listed, else the team's."""
        for c in self.lane_classes.values():
            if lane in c.get("lanes", []):
                return (c.get("model", self.lane_model), c.get("effort", self.effort),
                        c.get("coder", self.lane_coder))
        return (self.lane_model, self.lane_effort, self.lane_coder)

    def compact_window_of(self, name):
        """The auto-compact window a manifest sets for a session (orc_compact_window,
        an assistant's compact_window, else compact_window), or None: then codeteam
        sets none and Claude Code's own default applies (Bob, 2026-10-25: the 200k
        default made the models dumber; the 1M-window models compact at about 967k)."""
        default = self.m.get("compact_window")
        if name == "orc":
            v = self.m.get("orc_compact_window", default)
        elif name in self.assistants:
            v = self.assistants[name].get("compact_window", default)
        else:
            v = default
        return int(v) if v else None

    def effort_of(self, name):
        if name == "orc":
            return self.effort
        if name in self.assistants:
            return self.assistants[name].get("effort", self.effort)
        return self.lane_class_of(name)[1]

    def managed(self, name):
        return not self.assistants.get(name, {}).get("external", False)

    def staff(self):
        """The orchestrator and the managed assistants."""
        return ["orc", *[a for a in self.assistants if self.managed(a)]]

    def orc_name(self):
        """The orchestrator's session name: the manifest's orc_name when set, else Orc-<Title>."""
        v = self.m.get("orc_name")
        return v if v else f"Orc-{self.title}"

    def display(self, name):
        return self.orc_name() if name == "orc" else name

    @property
    def repo_name(self):
        if not self._repo_name:
            self._repo_name = host.repo_name_of(self.repo)
        return self._repo_name
