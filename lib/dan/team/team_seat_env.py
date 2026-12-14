"""Team.seat_env, bound in the class body in team/team.py."""
import json
from dataclasses import replace

from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.team import Session
from .team_session_env import apply_overrides
from .launch_agent import launch_agent
from .task_list_env import task_list_env
from .task_list_unset import task_list_unset
from .constants import CODETEAM2, CT_HOME, V2_DIR

# git over ssh never waits at a prompt (2026-11-04: loops and pushes hung at a passphrase).
GIT_SSH_COMMAND = ("/usr/bin/timeout 300 ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 "
                   "-o ServerAliveCountMax=4 -o BatchMode=yes")


def seat_env(self, s: Session) -> dict:
    """What a v2 seat starts with: {"flags": the claude flags before --add-dir, "exports": [[name, value], ...] in
    the launch script's order (a value of None is an `unset`; PATH keeps its $HOME and $PATH for the shell),
    "settings": the --settings}. v1's launch_flags, launch_exports and launch_settings give the shared part; v2's
    own additions go on top."""
    team = self.team_json()
    target = self.ports.seats.launch_target(team, s.key)
    model = _model(self, s, target.model)
    agent = launch_agent(self.cfg, s.kind, s.key, target.agent)
    launch = self.ports.seats.launch_config(s.key, replace(target, agent=agent, model=model))
    settings = launch.settings
    flags = launch.flags + ["--settings", json.dumps(settings)]
    if self.ports.files.exists(launch.mcp_file) and self.cfg.get("mcp", True):
        flags += ["--mcp-config", str(launch.mcp_file)]
        # `[v2] mcp_extra`: more MCP servers for this team only (Bob, 2026-11-04: artificial-analysis is
        # team-codeteam's, not every session's). A path, or a list of paths; ~ is expanded.
        extra = self.cfg.get("mcp_extra") or []
        for x in ([extra] if isinstance(extra, str) else extra):
            flags += ["--mcp-config", self.ports.files.expanduser(str(x))]
    return {"flags": flags, "exports": _exports(self, s, launch, team), "settings": settings}


def _is_docs(self, s: Session) -> bool:
    return s.kind == "staff" and seat_name(self.data.manifest or {}, "docs").lower() in (
        s.key.lower(), s.display.lower(), s.agent.lower()
    )


def _model(self, s: Session, model: str | None) -> str | None:
    if _is_docs(self, s):
        return (self.data.manifest.get("land") or {}).get("docs_model") or None
    if s.kind == "lane" and self.cfg.get("lane_model"):
        return self.cfg["lane_model"]
    if s.kind == "staff" and self.cfg.get("staff_model"):
        return self.cfg["staff_model"]
    return model


def _exports(self, s, launch, team):
    """v1's exports up to its last PATH entry, PATH dropped, then v2's additions, GIT_SSH_COMMAND, PATH and the
    task list's unset."""
    shared = launch.exports
    # After v1's last PATH come only its one unset (under [land] v55) and its lane block; neither is kept, and v2
    # writes its own lane block and its task list unset below.
    last_path = max(i for i, (name, _) in enumerate(shared) if name == "PATH")
    # A dict: an [env] name that v1 sets again keeps its first place and takes the later value.
    env = dict((name, value) for name, value in shared[:last_path] if name != "PATH")
    env.update({
        # v2: hooks that call codeteam (say, compact-now) reach codeteam2 instead.
        "CODETEAM_RUNTIME": "herdr", "CODETEAM_BIN": str(CODETEAM2),
        # herdr: the launcher execs claude, but say which agent this is anyway.
        "HERDR_AGENT": "claude",
    })
    # The task list goes in before the [v2.session_env] overlay, so a session's "" there removes it; off adds nothing,
    # and the script unsets an inherited value whenever the env carries none.
    env.update(task_list_env(self.cfg, self.product, s.key, s.kind, self.data))
    # Team.session_env, the [v2.session_env] overlay; v1's session_env (defaults + [env]) is in launch_exports.
    apply_overrides(env, self.session_env(s.key), self.expand)
    if self.retry_watchdog:
        # Claude Code's unattended retry mode waits out 429/529 errors and usage limits itself
        # (v1 typed a resume line after a backoff instead).
        env["CLAUDE_CODE_RETRY_WATCHDOG"] = "1"
    if s.kind == "lane":
        env.update(_lane_env(self, s.key, team["lanes"][s.key]))
    # GNU make reads MAKEFILES before the repo's Makefile, so zone-test-one, zone-check and warm work in every
    # tree of the repo, the work order trees of the orchestrator and staff included (Orc-Tessera #3953,
    # 2026-11-12: an orc lead's tree had no zone targets). It turns no guard on: CODETEAM_SWT does that.
    env["MAKEFILES"] = str(CT_HOME / "zone" / "zone.mk")
    if _is_docs(self, s):
        env["CODETEAM_SWT"] = None
    exports = [[k, v] for k, v in env.items()]
    exports.append(["GIT_SSH_COMMAND", GIT_SSH_COMMAND])
    # v1's head first: session_path_head's folders, codeteam's bin among them, whose swift, cargo and xcodebuild
    # go through codeteam-slot to the build queue (a `dev` slot job; zone/docs/INTERFACE.md).
    exports.append(["PATH", f"{':'.join(launch.path_head)}:{V2_DIR}/bin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"])
    # The script runs in a herdr pane's shell (the scheduler types `bash <script>` there), which may carry an inherited
    # task list, so a session given none unsets it.
    if task_list_unset(env):
        exports.append(["CLAUDE_CODE_TASK_LIST_ID", None])
    return exports


def _lane_env(self, key, r):
    """A lane seat's own variables, from its team.json entry `r`."""
    paths = self.ports.seats.lane_paths(key, r)
    env = {"CODETEAM_ZONE": r.get("path", "")}
    if r.get("test"):
        env["ZONE_TEST"] = r["test"]
    if r.get("owns"):
        env["CODETEAM_OWNS"] = ":".join(r["owns"])
    env["CODETEAM_SWT"] = str(paths.worktree)
    # zone-tool ledger writes here whatever the cwd: the folder the patrol, sweep and push-up read.
    env["CODETEAM_LEDGER_ROOT"] = str(paths.ledger)
    if paths.exchange is not None:
        env["CODETEAM_EXCHANGE"] = str(paths.exchange)
    return env
