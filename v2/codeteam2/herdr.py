"""A thin client for herdr (https://herdr.dev), the runtime codeteam v2 runs sessions on.

Everything goes through herdr's CLI, which prints one JSON object per command. Commands are
scoped to one herdr session (default "codeteam"), so codeteam's panes never mix with a
herdr the user runs for himself.
"""
import json
import os
import shutil
import subprocess
import time

HERDR_BIN = os.environ.get("CODETEAM_HERDR_BIN") or shutil.which("herdr") or "/opt/homebrew/bin/herdr"


class HerdrError(Exception):
    def __init__(self, code, message=""):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


class Herdr:
    def __init__(self, session="codeteam", log=None):
        self.session = session
        self.log = log or (lambda *_: None)

    # ------------------------------------------------------------------ plumbing
    def _env(self):
        env = dict(os.environ, HERDR_SESSION=self.session)
        env.pop("HERDR_SOCKET_PATH", None)
        return env

    def run(self, *args, timeout=60, raw=False):
        """Run one herdr command. JSON commands return their `result`; raw ones their text."""
        r = subprocess.run([HERDR_BIN, *map(str, args)], capture_output=True, text=True,
                           env=self._env(), timeout=timeout)
        if raw:
            if r.returncode:
                raise HerdrError("exit", (r.stderr or r.stdout).strip()[:500])
            return r.stdout
        text = (r.stdout.strip() or r.stderr.strip())
        data = None
        for line in reversed(text.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    data = json.loads(line)
                    break
                except ValueError:
                    continue
        if data is None:
            if r.returncode:
                raise HerdrError("exit", text[:500])
            return {}
        if data.get("error"):
            e = data["error"]
            raise HerdrError(e.get("code", "error"), e.get("message", ""))
        return data.get("result", data)

    # ------------------------------------------------------------------ server
    def server_running(self):
        r = subprocess.run([HERDR_BIN, "status", "server"], capture_output=True, text=True,
                           env=self._env(), timeout=15)
        return "status: running" in r.stdout

    def ensure_server(self, logfile=None):
        if self.server_running():
            return False
        out = open(logfile, "a") if logfile else subprocess.DEVNULL
        env = self._env()
        # The server may be started from cron (a bare PATH): give it Homebrew's and ~/.local/bin, where
        # claude lives, so herdr finds the agents' binaries for its own integration checks.
        env["PATH"] = f"/opt/homebrew/bin:{os.path.expanduser('~/.local/bin')}:" + env.get("PATH", "/usr/bin:/bin")
        subprocess.Popen([HERDR_BIN, "server", "--session", self.session], stdout=out, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, env=env, start_new_session=True)
        for _ in range(50):
            time.sleep(0.2)
            if self.server_running():
                return True
        raise HerdrError("server_start", f"herdr server --session {self.session} did not come up")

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

    def pane_read(self, pane, lines=40, source="recent-unwrapped"):
        return self.run("pane", "read", pane, "--source", source, "--lines", lines, raw=True)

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

    def agent_rename(self, target, name):
        return self.run("agent", "rename", target, name)

    def agent_prompt(self, target, text, wait=False, timeout_ms=None):
        args = ["agent", "prompt", target, text]
        if wait:
            args.append("--wait")
        if timeout_ms:
            args += ["--timeout", timeout_ms]
        return self.run(*args, timeout=(timeout_ms / 1000 + 15) if timeout_ms else 60)

    def agent_send_keys(self, target, *keys):
        return self.run("agent", "send-keys", target, *keys)

    def agent_read(self, target, lines=60):
        return self.run("agent", "read", target, "--source", "recent-unwrapped", "--lines", lines, raw=True)

    def agent_screen(self, target, lines=40):
        """What is on the agent's screen now, with its colours (screen.draft reads the input box from it)."""
        return self.run("agent", "read", target, "--source", "visible", "--lines", lines, "--format", "ansi",
                        raw=True, timeout=20)

    def notify(self, title, body=""):
        try:
            return self.run("notification", "show", title, "--body", body, "--sound", "request")
        except HerdrError:
            return None
