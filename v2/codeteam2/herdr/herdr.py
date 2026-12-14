"""Herdr: one herdr session's client. run is in herdr_run.py, server_running in herdr_server_running.py,
ensure_server in herdr_ensure_server.py, agent_identity in herdr_agent_identity.py and agent_process in
herdr_agent_process.py, bound here so Herdr.run and patch.object(Herdr, ...) behave as on
any method. foreground_leader in herdr_foreground_leader.py is the pane lookup both agent_* share; it is not bound on
Herdr."""
import os

from . import herdr_agent_identity, herdr_agent_process, herdr_ensure_server, herdr_run, herdr_server_running
from dan.model.errors import HerdrError


class Herdr:
    def __init__(self, session="codeteam", log=None):
        self.session = session
        self.log = log or (lambda *_: None)
        self.last_action = 0.0

    # ------------------------------------------------------------------ plumbing
    def _env(self):
        env = dict(os.environ, HERDR_SESSION=self.session)
        env.pop("HERDR_SOCKET_PATH", None)
        return env

    run = herdr_run.run

    # ------------------------------------------------------------------ server
    server_running = herdr_server_running.server_running
    ensure_server = herdr_ensure_server.ensure_server

    # ------------------------------------------------------------------ layout
    def workspaces(self):
        return self.run("workspace", "list").get("workspaces", [])

    def workspace_create(self, cwd, label, env=None):
        args = ["workspace", "create", "--cwd", cwd, "--label", label, "--no-focus"]
        for k, v in (env or {}).items():
            args += ["--env", f"{k}={v}"]
        return self.run(*args)

    def tabs(self, workspace):
        return self.run("tab", "list", "--workspace", workspace).get("tabs", [])

    def tab_create(self, workspace, cwd, label):
        return self.run("tab", "create", "--workspace", workspace, "--cwd", cwd, "--label", label, "--no-focus")

    def tab_rename(self, tab, label):
        return self.run("tab", "rename", tab, label)

    def panes(self, workspace=None):
        args = ["pane", "list"] + (["--workspace", workspace] if workspace else [])
        return self.run(*args).get("panes", [])

    def pane_split(self, pane, direction, cwd):
        return self.run("pane", "split", pane, "--direction", direction, "--cwd", cwd, "--no-focus")

    def pane_rename(self, pane, label):
        return self.run("pane", "rename", pane, label)

    def pane_run(self, pane, command):
        return self.run("pane", "run", pane, command)

    def pane_metadata(self, pane, source, display=None, tokens=None):
        """Display-only metadata in herdr's sidebar (never the agent's state)."""
        args = ["pane", "report-metadata", pane, "--source", source]
        if display:
            args += ["--display-agent", display]
        for k, v in (tokens or {}).items():
            args += ["--token", f"{k}={v}"] if v not in (None, "") else ["--clear-token", k]
        return self.run(*args)

    def pane_close(self, pane):
        return self.run("pane", "close", pane)

    def workspace_close(self, workspace):
        return self.run("workspace", "close", workspace)

    # ------------------------------------------------------------------ agents
    def agents(self):
        return self.run("agent", "list").get("agents", [])

    def agent_get(self, target: str) -> dict:
        return self.run("agent", "get", target).get("agent", {})

    agent_identity = herdr_agent_identity.agent_identity
    agent_process = herdr_agent_process.agent_process

    def agent_rename(self, target, name):
        return self.run("agent", "rename", target, name)

    def agent_prompt(self, target, text, wait=False):
        args = ["agent", "prompt", target, text]
        if wait:
            args.append("--wait")
        return self.run(*args)

    def agent_send_keys(self, target, *keys):
        return self.run("agent", "send-keys", target, *keys)

    def agent_read(self, target, lines=60):
        return self.run("agent", "read", target, "--source", "recent-unwrapped", "--lines", lines, raw=True)

    def agent_screen(self, target, lines=40):
        """What is on the agent's screen now, with its colours (screen.draft reads the input box from it)."""
        return self.run("agent", "read", target, "--source", "visible", "--lines", lines, "--format", "ansi",
                        raw=True)

    def notify(self, title, body=""):
        try:
            return self.run("notification", "show", title, "--body", body, "--sound", "request")
        except HerdrError:
            return None
