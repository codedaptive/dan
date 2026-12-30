"""Translate the bound v1 runtime into typed seat and launch data."""
import os
import re
from collections.abc import Mapping, Sequence
from functools import partial
from pathlib import Path

from dan.manifest.check_codex_launch import check_codex_launch
from dan.manifest.codex_profile_stem import codex_profile_stem
from dan.manifest.codex_project_dirs import codex_project_dirs
from dan.model.codex_launch_refused import CodexLaunchRefused
from dan.model.errors import FileError
from dan.model.team import LanePaths, LaunchConfig, LaunchTarget, SeatData, TeamJson, Zone


class LegacySeats:
    def __init__(self, v1, team, *, install_record: Mapping | None = None, hooks_sha256: str | None = None):
        self._v1 = v1
        self.session = team
        self.data = SeatData(team.m, team.root, team.home, team.lane_dir(""), tuple(team.staff()),
                             tuple(team.seats()), team.assistants, team.general,
                             {key: team.assistant_channel(key) for key in team.assistants})
        self.inbox = team.inbox
        self.team_json = partial(v1.load_team, team)
        self.render_roles = partial(v1.render_roles, team)
        self._codex_home = team.home / "codex-home"
        self._hooks_sha256 = hooks_sha256
        self.codex_bin = (install_record or {}).get("codex_path")
        self.team_config = str(self._codex_home / "config.toml")
        self.policy = v1.ports.files.expanduser("~/.codeteam/codex-launch-policy.toml")

    def snapshot(self, seat: str) -> str:
        folder = self._codex_home / "profiles"
        name = re.compile(re.escape(f"dan-{self.session.product}-{seat}-") + r"[0-9a-f]{64}\.toml")
        found = [path for path in self._v1.ports.files.glob(folder, "*.toml") if name.fullmatch(path.name)]
        if len(found) != 1:
            raise CodexLaunchRefused(seat, "profile-ambiguous" if found else "profile-missing",
                                     f"{len(found)} profile snapshots for the seat in {folder}")
        return str(found[0])

    def check_codex_launch(self, display: str, argv: Sequence[str], env: Mapping[str, str], *, snapshot: str,
                           policy: str, team_config: str, seat: str, effort: str | None) -> None:
        read = partial(self._read_codex, seat)
        profile = read(snapshot, "profile-missing")
        check_codex_launch(self.session.product, seat, profile,
                           read(team_config, "config-missing"), argv, policy=read(policy, "policy-missing"),
                           environ=self._v1.ports.env,
                           hooks_file=read(self._codex_hooks(seat), "codex-trust-stale", "; run the approval step"),
                           trusted_hooks_sha256=self._hooks_sha256, effort=effort,
                           project_dirs=self._project_dirs())
        checked = self._codex_home / "profiles" / f"{codex_profile_stem(self.session.product, seat, profile)}.toml"
        if snapshot != str(checked):
            raise CodexLaunchRefused(seat, "profile-flag", f"snapshot {snapshot} is not the checked profile {checked}")

    def _project_dirs(self) -> frozenset[str]:
        t, lanes = self.session, self.team_json()["lanes"]
        return codex_project_dirs(
            t.root, t.repo,
            {name: t.assistant_cwd(name) for name in t.staff()},
            (self._v1.lane_cwd(t, name, rec) for name, rec in lanes.items()),
        )

    def _read_codex(self, seat: str, path: str | Path, reason: str, remedy: str = "") -> bytes:
        try:
            return self._v1.ports.files.read_bytes(path)
        except FileError as error:
            raise CodexLaunchRefused(seat, reason, f"{error}{remedy}") from error

    def _codex_hooks(self, seat: str) -> Path:
        plugin = f"ccdan@dan-{self.session.product}"
        versions = [path for path in self._v1.ports.files.glob(self._codex_home / "plugins", f"**/{plugin}/*")
                    if re.fullmatch(r"\d+(\.\d+)*", path.name)]
        if not versions:
            raise CodexLaunchRefused(seat, "codex-trust-stale",
                                     f"no installed {plugin} version; run the approval step")
        latest = max(versions, key=lambda path: [int(part) for part in path.name.split(".")])
        return latest / "hooks" / "hooks.json"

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
