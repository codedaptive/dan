"""Settings, per-event guard state and the ports supplied by the program."""
from __future__ import annotations

import stat
from functools import cached_property, partial
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

from dan.hooks.team_place import TeamPlace
from dan.paths.codeteam2 import CODETEAM2
from dan.paths.context_state import context_state_path

if TYPE_CHECKING:
    from dan.ports.hooks import HookPorts


class Session:
    """Each hook event starts with fresh settings, alias bindings and recursion budgets."""

    def __init__(self, ports: HookPorts, env, *, root, cwd, python, parent_pid, stdin, stdout, stderr, platform="linux",
                 read_codex_turn=lambda files, path: None, record_disabled_feature=None, claude_child=None):
        self.ports, self.env, self.platform = ports, env, platform
        self.read_codex_turn = read_codex_turn
        self.record_disabled_feature = record_disabled_feature
        self.claude_child = claude_child
        self.root, self.cwd, self.python, self.parent_pid = root, cwd, python, parent_pid
        self.stdin, self.stdout, self.stderr = stdin, stdout, stderr
        self.state = SimpleNamespace(_WALLS=None, _MANIFEST=None, AGENT_ID="", AGENT_TYPE="", ASK=None, REFEED=0,
                                     TOP_LEVEL_COMMAND="", SUBSTITUTIONS_JUDGED=0, _depth=0, _judged=0,
                                     _judging=0, _SET_ON_LINE={}, _UNSET_USES={})
        self.place = place = TeamPlace.of(env, ports.files)
        self.HOME, self.SWT, self.CT_HOME = place.home, place.swt, place.ct_home
        self.LANE_DIR, self.TEAM_ROOT = place.lane_dir, place.team_root
        self.MANIFEST, self.manifest = place.explicit_manifest, place.manifest
        self.ZONE = env.get("CODETEAM_ZONE", "").strip().strip("/")
        self.LANE = env.get("CODETEAM_SESSION", "")
        self.CT_BIN = self.expand(env.get("CODETEAM_BIN") or str(CODETEAM2))
        self.LOG = self.HOME / ".claude/audit/hook-events.log"
        self.CCWUJI = self.expand(env.get("CODETEAM_CCWUJI") or "ccwuji")
        self.PENDING_MOOT = self.LANE_DIR / "ledger/memory/pending-moot.md" if self.LANE_DIR else None
        self.PROTECTED = [str(self.HOME / "devlop"), str(self.HOME / "dev_docs")]
        self.ENV_OWNS = env.get("CODETEAM_OWNS", "").split(":")
        self.MOOT = self.TEAM_ROOT is None or self.TEAM_ROOT.name.removeprefix("team-") == "moot"
        manifest = self.MANIFEST if "CODETEAM_MANIFEST" in env else "x"
        self.CONTEXT_STATE = context_state_path(self.SWT, self.CT_HOME, manifest, self.LANE)
        self.ORC_ZONE = self.LANE == "orc" and not self.SWT and bool(self.MANIFEST)
        self.outside = "outside your walls" if self.SWT else "outside any repository"

    @property
    def PREPARE_AT(self):
        return float(self.env.get("CT_CTX_PREPARE", "0.70"))

    @property
    def STATE(self):
        return self.expanded(Path(self.env.get("CODETEAM_EFFORT_STATE", "~/.cache/codeteam/effort-mode")))

    @cached_property
    def TEAM(self) -> dict:
        return self.place.read_manifest()

    @cached_property
    def ORC(self) -> str:
        from dan.manifest.seats import seat_name
        return seat_name(self.TEAM, "orchestrator")

    def output(self, text):
        print(text, file=self.stdout)

    def expand(self, path):
        if path is None:
            raise TypeError("expected a path")
        return self.place.expand(str(path) if isinstance(path, Path) else path)

    def expanded(self, path):
        return Path(self.expand(path))

    def resolved(self, path):
        return Path(self.ports.files.realpath(path))

    def isdir(self, path):
        try:
            return self.ports.files.info(path).is_dir
        except (OSError, ValueError):
            return False

    def isfile(self, path):
        try:
            return self.ports.files.info(path).is_file
        except (OSError, ValueError):
            return False

    def lexists(self, path):
        try:
            self.ports.files.link_mode(path)
            return True
        except (OSError, ValueError):
            return False

    def islink(self, path):
        try:
            return stat.S_ISLNK(self.ports.files.link_mode(path))
        except (OSError, ValueError):
            return False

    def tail(self, path, size):
        return self.ports.files.read_bytes(path, offset=max(0, self.ports.files.info(path).size - size))

    def read_tail(self, path, size):
        from dan.transcripts.tail import tail_lines
        try:
            return tail_lines(self.tail(path, size))
        except OSError:
            return None

    @cached_property
    def load_walls(self):
        from dan.hooks.zone_guard.ownership import load_walls
        return partial(load_walls, read_text=self.ports.files.read_text,
                       read_manifest=partial(self.ports.files.read_manifest, binary=True), expand=self.expand)

    @cached_property
    def lane_own_owns(self):
        from dan.hooks.zone_guard.ownership import lane_own_owns
        return partial(lane_own_owns, self.ports.files.read_text)

    def branch(self, repo):
        from dan.model.errors import GitError
        try:
            return (self.ports.git.symbolic_ref(repo) or "HEAD").removeprefix("refs/heads/")
        except GitError:
            return ""

    def dirty_paths(self, repo):
        from dan.model.errors import GitError
        try:
            return self.ports.git.status(repo, untracked="normal")
        except GitError:
            return {}

    @cached_property
    def check_command(self):
        from dan.hooks.zone_guard.check_command import check_command
        return check_command

    @cached_property
    def zone_ref_move(self):
        from dan.hooks.zone_guard.zone_ref_move import zone_ref_move
        return zone_ref_move

    @cached_property
    def bash_target(self):
        from dan.hooks.harness_guard.bash_target import bash_target
        return bash_target
