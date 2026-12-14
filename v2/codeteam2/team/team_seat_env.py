"""Team.seat_env, bound in the class body in team/team.py."""
import json
import os

from .seat_name import seat_name
from ..launch_agent import launch_agent
from ..task_list_env import task_list_env
from ..task_list_unset import task_list_unset
from .constants import CODETEAM2, CT_HOME, V2_DIR
from .load_v1 import v1
from dan.model.team import Session

# git over ssh never waits at a prompt (2026-11-04: loops and pushes hung at a passphrase).
GIT_SSH_COMMAND = ("/usr/bin/timeout 300 ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 "
                   "-o ServerAliveCountMax=4 -o BatchMode=yes")


def seat_env(self, s: Session) -> dict:
    """What a v2 seat starts with: {"flags": the claude flags before --add-dir, "exports": [[name, value], ...] in
    the launch script's order (a value of None is an `unset`; PATH keeps its $HOME and $PATH for the shell),
    "settings": the --settings}. v1's launch_flags, launch_exports and launch_settings give the shared part; v2's
    own additions go on top."""
    t, team = self.t, self.team_json()
    _, display, agent, _, mode, model = v1.launch_target(t, team, s.key)
    model = _model(self, s, model)
    agent = launch_agent(self.cfg, s.kind, s.key, agent)
    settings = v1.launch_settings(t, s.key, display)
    flags = v1.launch_flags(t, s.key, agent, mode, model) + ["--settings", json.dumps(settings)]
    if v1.MCP_FILE.exists() and self.cfg.get("mcp", True):
        flags += ["--mcp-config", str(v1.MCP_FILE)]
        # `[v2] mcp_extra`: more MCP servers for this team only (Bob, 2026-11-04: artificial-analysis is
        # team-codeteam's, not every session's). A path, or a list of paths; ~ is expanded.
        extra = self.cfg.get("mcp_extra") or []
        for x in ([extra] if isinstance(extra, str) else extra):
            flags += ["--mcp-config", os.path.expanduser(str(x))]
    return {"flags": flags, "exports": _exports(self, s, display, model, team), "settings": settings}


def _is_docs(self, s: Session) -> bool:
    return s.kind == "staff" and seat_name(self.t.m or {}, "docs").lower() in (
        s.key.lower(), s.display.lower(), s.agent.lower()
    )


def _model(self, s: Session, model: str) -> str | None:
    if _is_docs(self, s):
        return (self.t.m.get("land") or {}).get("docs_model") or None
    if s.kind == "lane" and self.cfg.get("lane_model"):
        return self.cfg["lane_model"]
    if s.kind == "staff" and self.cfg.get("staff_model"):
        return self.cfg["staff_model"]
    return model


def _exports(self, s, display, model, team):
    """v1's exports up to its last PATH entry, PATH dropped, then v2's additions, GIT_SSH_COMMAND, PATH and the
    task list's unset."""
    t = self.t
    shared = v1.launch_exports(t, s.key, display, model)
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
    env.update(task_list_env(self.cfg, self.product, s.key, s.kind, t))
    # Team.session_env, the [v2.session_env] overlay; v1's session_env (defaults + [env]) is in launch_exports.
    for k, v in self.session_env(s.key).items():
        if v == "":
            env.pop(k, None)
        else:
            env[k] = t.expand(v)
    if self.retry_watchdog:
        # Claude Code's unattended retry mode waits out 429/529 errors and usage limits itself
        # (v1 typed a resume line after a backoff instead).
        env["CLAUDE_CODE_RETRY_WATCHDOG"] = "1"
    if s.kind == "lane":
        env.update(_lane_env(self.t, s.key, team["lanes"][s.key]))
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
    exports.append(["PATH", f"{':'.join(v1.session_path_head(t))}:{V2_DIR}/bin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"])
    # The script runs in a herdr pane's shell (the scheduler types `bash <script>` there), which may carry an inherited
    # task list, so a session given none unsets it.
    if task_list_unset(env):
        exports.append(["CLAUDE_CODE_TASK_LIST_ID", None])
    return exports


def _lane_env(t, key, r):
    """A lane seat's own variables, from its team.json entry `r`."""
    env = {"CODETEAM_ZONE": r.get("path", "")}
    if r.get("test"):
        env["ZONE_TEST"] = r["test"]
    if r.get("owns"):
        env["CODETEAM_OWNS"] = ":".join(r["owns"])
    env["CODETEAM_SWT"] = str(v1.lane_wt(t, key, r))
    # zone-tool ledger writes here whatever the cwd: the folder the patrol, sweep and push-up read.
    env["CODETEAM_LEDGER_ROOT"] = str(v1.lane_ledger_dir(t, key, r))
    if not t.lab:
        env["CODETEAM_EXCHANGE"] = str(t.ex_wt())
    return env
