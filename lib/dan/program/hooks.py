"""Compose just the services a hook uses. Most tool calls need neither Git nor a child process."""
import os
import sys
from functools import cached_property
from typing import TYPE_CHECKING

from dan.hooks.team_place import TeamPlace
from dan.program.local_git import LocalGit

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path
    from dan.ports.hook_team import HookTeam
    from dan.ports.team_memory import TeamMemory
    from dan.team.team import Team


class LocalPorts(LocalGit):
    def __init__(self, env):
        self.env = env

    @cached_property
    def place(self) -> TeamPlace:
        return TeamPlace.of(self.env, self.files)

    @cached_property
    def team(self) -> "HookTeam":
        from dan.team.team_hook import team_hook
        return team_hook(self.files, self.place.manifest)

    @cached_property
    def team_memory(self) -> "TeamMemory":
        from dan.program.team_memory import team_memory
        return team_memory(*self.place.pick_args())

    @cached_property
    def memory_check(self) -> "Callable[..., str | None]":
        from functools import partial
        from pathlib import Path
        from dan.program.verb_access import verb_access
        return partial(
            verb_access, self.place.read_manifest(), self.env,
            machine_toml=Path(self.env["HOME"]) / ".codeteam" / "machine.toml",
            manifest_path=Path(self.place.manifest), files=self.files,
        )

    @cached_property
    def guarded(self):
        from dan.adapters.git import GitAdapter
        return GitAdapter(self.proc, self.files, env=self.env, guarded=True)

    @cached_property
    def generated_crossing(self):
        from dan.paths.walls import generated_crossing
        return generated_crossing

    @cached_property
    def generated_key(self):
        from functools import partial
        from dan.zone.workspace import generated_key
        return partial(generated_key, files=self.files)

    @cached_property
    def is_user(self) -> "Callable[[str], bool]":
        from functools import partial
        from dan.team.team import Team
        return partial(Team.is_user, Team)

    def _run_team(self) -> "Team":
        from functools import partial
        from pathlib import Path
        from dan.adapters.team import LegacySeats
        from dan.model.team import TeamSettings
        from dan.ports.team import TeamPorts
        from dan.program.session import open_session, runtime_ports
        from dan.team.team import Team

        session = open_session(runtime_ports(), None)
        manifest = session.Team(self.place.manifest)
        home = Path(self.env["HOME"])
        ports = TeamPorts(session.ports.files, session.ports.clock, LegacySeats(session, manifest),
                          home / ".claude/tasks", partial(print, file=sys.stderr), self.env)
        return Team(str(manifest.manifest), TeamSettings("16", home / ".claude.json", {}), ports)

    def record_disabled_feature(self, key: str, feature: str) -> None:
        from dan.team.team_record_disabled_feature import record_disabled_feature

        record_disabled_feature(self._run_team(), key, feature)

    def claude_child(self, parent_seat: str, model: str, prompt: str, cwd: "Path"):
        from dan.team.team_claude_child import launch_claude_child

        return launch_claude_child(self._run_team(), parent_seat, model, prompt, cwd)


def session(*, worktree=False):
    from pathlib import Path
    from dan.hooks.session import Session
    from dan.seat.read_codex_turn import read_codex_turn

    root = Path(__file__).resolve().parents[3]
    env = dict(os.environ)
    env.setdefault("HOME", str(Path.home()))
    if worktree:
        env["PATH"] = "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + env.get("PATH", "")
    ports = LocalPorts(env)
    ctx = Session(ports, env, root=root, cwd=os.getcwd(), python=sys.executable,
                  parent_pid=os.getppid(), stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr,
                  platform=sys.platform, read_codex_turn=read_codex_turn,
                  record_disabled_feature=ports.record_disabled_feature, claude_child=ports.claude_child)
    ports.place = ctx.place
    return ctx
