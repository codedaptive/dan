"""Settings, per-event guard state and the ports supplied by the program."""
from __future__ import annotations

import stat
from functools import cached_property, partial
from pathlib import Path
from types import SimpleNamespace
from typing import TYPE_CHECKING

from dan.paths.context_state import context_state_path
from dan.paths.env_name import env_name

if TYPE_CHECKING:
    from dan.ports.hooks import HookPorts


class Session:
    """Each hook event starts with fresh settings, alias bindings and recursion budgets."""

    def __init__(self, ports: HookPorts, env, *, root, cwd, python, parent_pid, stdin, stdout, stderr):
        self.ports = ports
        self.env = env
        self.root, self.cwd, self.python, self.parent_pid = root, cwd, python, parent_pid
        self.stdin, self.stdout, self.stderr = stdin, stdout, stderr
        self.state = SimpleNamespace(_WALLS=None, _MANIFEST=None, AGENT_ID="", AGENT_TYPE="", CALL_PATHS=(), ASK=None,
                                     REFEED=0, OWN_INPUT=0, TOP_LEVEL_COMMAND="", TILDE_QUOTES={}, QUOTED_WORDS={},
                                     LITERAL_WORDS=frozenset(), EXPORTED={}, AHEAD=False,
                                     SUBSTITUTIONS_JUDGED=0, _depth=0, _judged=0, _judging=0,
                                     _SET_ON_LINE={}, _UNSET_USES={}, ORCHESTRATOR_OWNS=False,
                                     GIT_LINE_ALIASES={}, ALIAS_BODIES_JUDGED=set())
        self.HOME = Path(env["HOME"])
        self.ZONE = env.get(env_name("CODETEAM_ZONE"), "").strip().strip("/")
        self.SWT = self.expand(env.get(env_name("CODETEAM_SWT"), ""))
        self.LANE = env.get(env_name("CODETEAM_SESSION"), "")
        ct_home = env.get(env_name("CODETEAM_HOME"), "")
        self.CT_HOME = self.expanded(ct_home if ct_home.strip() else self.HOME / "devlop/codeteam")
        self.CT_BIN = self.expand(env.get(env_name("CODETEAM_BIN")) or str(self.CT_HOME / "bin/codeteam"))
        self.LOG = self.HOME / ".claude/audit/hook-events.log"
        self.CCWUJI = self.expand(env.get(env_name("CODETEAM_CCWUJI")) or "ccwuji")
        self.LANE_DIR = Path(self.SWT).parent if self.SWT else None
        self.PENDING_MOOT = self.LANE_DIR / "ledger/memory/pending-moot.md" if self.LANE_DIR else None
        self.TEAM_ROOT = self.LANE_DIR.parent.parent if self.LANE_DIR else None
        self.PROTECTED = [str(self.HOME / "devlop"), str(self.HOME / "dev_docs")]
        self.ENV_OWNS = env.get(env_name("CODETEAM_OWNS"), "").split(":")
        self.MOOT = self.TEAM_ROOT is None or self.TEAM_ROOT.name.removeprefix("team-") == "moot"
        manifest_key = env_name("CODETEAM_MANIFEST")
        self.MANIFEST = self.expand(env.get(manifest_key, ""))
        manifest = self.MANIFEST if manifest_key in env else "x"
        self.CONTEXT_STATE = context_state_path(self.SWT, self.CT_HOME, manifest, self.LANE)
        self.ORC_ZONE = self.LANE == "orc" and not self.SWT and bool(self.MANIFEST)
        name = self.TEAM_ROOT.name.removeprefix("team-") if self.TEAM_ROOT else ""
        self.manifest = self.MANIFEST or str(self.CT_HOME / "teams" / f"{name}.toml")
        self.outside = "outside your walls" if self.SWT else "outside any repository"

    @property
    def PREPARE_AT(self):
        return float(self.env.get("CT_CTX_PREPARE", "0.70"))

    @property
    def STATE(self):
        return self.expanded(Path(self.env.get(env_name("CODETEAM_EFFORT_STATE"), "~/.cache/codeteam/effort-mode")))

    @cached_property
    def ORC(self):
        from dan.manifest.seats import seat_name
        try:
            team = self.ports.files.read_manifest(self.manifest, binary=True)
        except (OSError, ValueError, RuntimeError):
            team = {}
        return seat_name(team, "orchestrator")

    def output(self, text):
        print(text, file=self.stdout)

    def expand(self, path):
        if path is None:
            raise TypeError("expected a path")
        path = str(path) if isinstance(path, Path) else path
        return self.ports.files.expand_home(path, str(self.HOME)) if path.startswith("~") else path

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
