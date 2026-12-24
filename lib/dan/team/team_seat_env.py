"""Team.seat_env, bound in the class body in team/team.py."""
import json
from dataclasses import replace

from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.team import Session
from dan.paths.env_name import env_name
from .team_session_env import apply_overrides
from .launch_agent import launch_agent
from .task_list_env import task_list_env
from .task_list_unset import task_list_unset
from .constants import CODETEAM2, CT_HOME, V2_DIR

GIT_SSH_COMMAND = ("/usr/bin/timeout 300 ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 "
                   "-o ServerAliveCountMax=4 -o BatchMode=yes")


def seat_env(self, s: Session) -> dict:
    team = self.team_json()
    target = self.ports.seats.launch_target(team, s.key)
    model = _model(self, s, target.model)
    agent = launch_agent(self.cfg, s.kind, s.key, target.agent)
    launch = self.ports.seats.launch_config(s.key, replace(target, agent=agent, model=model))
    settings = launch.settings
    flags = launch.flags + ["--settings", json.dumps(settings)]
    if self.ports.files.exists(launch.mcp_file) and self.cfg.get("mcp", True):
        flags += ["--mcp-config", str(launch.mcp_file)]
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
    shared = launch.exports
    last_path = max(i for i, (name, _) in enumerate(shared) if name == "PATH")
    env = dict((name, value) for name, value in shared[:last_path] if name != "PATH")
    env.update({
        env_name("CODETEAM_RUNTIME"): "herdr", env_name("CODETEAM_BIN"): str(CODETEAM2),
        "HERDR_AGENT": "claude",
    })
    env.update(task_list_env(self.cfg, self.product, s.key, s.kind, self.data))
    apply_overrides(env, self.session_env(s.key), self.expand)
    if self.retry_watchdog:
        env["CLAUDE_CODE_RETRY_WATCHDOG"] = "1"
    if s.kind == "lane":
        env.update(_lane_env(self, s.key, team["lanes"][s.key]))
    env["MAKEFILES"] = str(CT_HOME / "zone" / "zone.mk")
    if _is_docs(self, s):
        env[env_name("CODETEAM_SWT")] = None
    exports = [[k, v] for k, v in env.items()]
    exports.append(["GIT_SSH_COMMAND", GIT_SSH_COMMAND])
    exports.append(["PATH", f"{':'.join(launch.path_head)}:{V2_DIR}/bin:/opt/homebrew/bin:$HOME/.local/bin:$PATH"])
    if task_list_unset(env):
        exports.append(["CLAUDE_CODE_TASK_LIST_ID", None])
    return exports


def _lane_env(self, key, r):
    paths = self.ports.seats.lane_paths(key, r)
    env = {env_name("CODETEAM_ZONE"): r.get("path", "")}
    if r.get("test"):
        env["ZONE_TEST"] = r["test"]
    if r.get("owns"):
        env[env_name("CODETEAM_OWNS")] = ":".join(r["owns"])
    env[env_name("CODETEAM_SWT")] = str(paths.worktree)
    env[env_name("CODETEAM_LEDGER_ROOT")] = str(paths.ledger)
    if paths.exchange is not None:
        env[env_name("CODETEAM_EXCHANGE")] = str(paths.exchange)
    return env
