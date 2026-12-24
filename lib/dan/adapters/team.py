"""Translate the bound v1 runtime into typed seat and launch data."""
import os
from functools import partial
from pathlib import Path

from dan.model.team import LanePaths, LaunchConfig, LaunchTarget, SeatData, TeamJson, Zone


class LegacySeats:
    def __init__(self, v1, team):
        self._v1 = v1
        self.session = team
        self.data = SeatData(team.m, team.root, team.home, team.lane_dir(""), tuple(team.staff()),
                             tuple(team.seats()), team.assistants, team.general,
                             {key: team.assistant_channel(key) for key in team.assistants})
        self.inbox = team.inbox
        self.team_json = partial(v1.load_team, team)
        self.render_roles = partial(v1.render_roles, team)

    def launch_target(self, team: TeamJson, key: str, resume_sid: str | None = None) -> LaunchTarget:
        t, v1 = self.session, self._v1
        cwd, display, agent, role, mode, model = v1.launch_target(t, team, key)
        transcript = v1.transcript_of(os.path.realpath(cwd), resume_sid) if resume_sid else None
        return LaunchTarget(Path(cwd), display, agent, role, mode, model, t.session_dir(key),
                            v1.CLAUDE_BIN, transcript)

    def launch_config(self, key: str, target: LaunchTarget) -> LaunchConfig:
        v1, t = self._v1, self.session
        settings = v1.launch_settings(t, key, target.display)
        flags = v1.launch_flags(t, key, target.agent, target.mode, target.model)
        exports = v1.launch_exports(t, key, target.display, target.model)
        return LaunchConfig(flags, settings, exports, v1.session_path_head(t), v1.MCP_FILE)

    def lane_paths(self, key: str, lane: Zone) -> LanePaths:
        v1, t = self._v1, self.session
        return LanePaths(v1.lane_wt(t, key, lane), v1.lane_ledger_dir(t, key, lane),
                         None if t.lab else t.ex_wt())
