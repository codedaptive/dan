"""Session-scoped herdr CLI and tmux operations. The program supplies the Launchd port."""
import io
import json
import os
import plistlib
import re
import shlex
from collections.abc import Mapping
from pathlib import Path

from dan.model.errors import (
    FileError,
    HerdrError,
    LaunchdError,
    ProcessError,
    TmuxError,
)
from dan.model.jobs import herdr_label, old_label
from dan.ports.clock import Clock
from dan.ports.files import Files
from dan.ports.launchd import Launchd
from dan.ports.proc import Proc


def _text(data):
    # Match subprocess text mode, including strict decoding and universal newlines.
    with io.TextIOWrapper(io.BytesIO(data), encoding="utf-8") as stream:
        return stream.read()


def _answer(returncode, stdout, stderr, *, plugin=False):
    text = stdout.strip() or stderr.strip()
    for line in reversed(text.splitlines()):
        if not (line if plugin else line.strip()).startswith("{"):
            continue
        try:
            data = json.loads(line)
        except ValueError:
            continue
        if plugin:
            return data.get("result", {})
        if error := data.get("error"):
            raise HerdrError(error.get("code", "error"), error.get("message", ""))
        return data.get("result", data)
    if returncode:
        raise HerdrError("exit", text[:500])
    return {}


class TerminalPanes:
    def __init__(self, proc: Proc, files: Files, clock: Clock, session: str, *, herdr: str, tmux: str,
                 socket: str, env: Mapping[str, str], directory: Path, use_terminal: bool, launchd: Launchd | None = None,
                 plugin: bool = False):
        self.proc, self.files, self.clock = proc, files, clock
        self.session, self._jobs, self._dir = session, launchd, directory
        self._herdr, self._tmux, self._socket = herdr, tmux, socket
        self._use_terminal = use_terminal
        self._environment = env
        self._plugin = plugin
        self.last_action = 0.0

    def _env(self, *, detached=False):
        env = dict(self._environment, HERDR_SESSION=self.session)
        if not detached:
            env.pop("HERDR_SOCKET_PATH", None)
        return env

    def _call(self, group, action, *args, raw=False, timeout=30):
        if self._plugin:
            # The plugin inherits HERDR_SOCKET_PATH. A focused-pane lookup tolerates malformed output.
            result = self.proc.run([self._herdr, group, action, *map(str, args)], stdin=None)
            stdout = _text(result.stdout)
            _text(result.stderr)  # The plugin also decodes captured stderr in text mode.
            return _answer(0, stdout, "", plugin=True)
        try:
            r = self.proc.run([self._herdr, group, action, *map(str, args)], env=self._env(),
                              stdin=None, timeout=timeout)
            stdout, stderr = _text(r.stdout), _text(r.stderr)
        except ProcessError as exc:
            if exc.timeout is not None:
                raise HerdrError("timeout", f"herdr {group} {action} timed out after {timeout}s") from exc
            raise HerdrError("exit", str(exc)) from exc
        finally:
            if group != "status" and action not in ("list", "read", "get", "process-info", "show", "report-metadata"):
                self.last_action = self.clock.monotonic()
        if group == "status":
            return "status: running" in stdout
        if not raw:
            return _answer(r.returncode, stdout, stderr)
        if r.returncode:
            raise HerdrError("exit", (stderr or stdout).strip()[:500])
        return stdout

    def server_running(self):
        return self._call("status", "server", timeout=15)

    def ensure_server(self, logfile=None):
        if self.server_running():
            return False
        if self._jobs is None:
            raise HerdrError("server_start", "no launchd service configured")
        label = herdr_label(self.session)
        try:
            self.files.ensure_folder(self._dir, private=True)
            lock = self.files.lock(self._dir / f"{label}.lock", mode=0o666)
            if lock is None:
                raise HerdrError("server_start", "could not lock the server directory")
            try:
                if self.server_running():
                    return False
                if not self._pid(label):
                    self._start_job(label, logfile)
                for _ in range(50):
                    self.clock.sleep(0.2)
                    if self.server_running():
                        return True
            finally:
                self.files.unlock(lock)
        except (FileError, ValueError, LaunchdError) as exc:
            raise HerdrError("server_start", str(exc)) from exc
        raise HerdrError("server_start", f"herdr server --session {self.session} did not come up")

    def _pid(self, label):
        match = re.search(r"^\s*pid\s*=\s*(\d+)\s*$", self._jobs.job_status(label) or "", re.MULTILINE)
        return match.group(1) if match else None

    def _start_job(self, label, logfile):
        # Recheck before bootout. Never stop a process we did not identify.
        for name in (label, old_label(label)):
            if pid := self._pid(name):
                raise HerdrError("server_start", f"gui/{os.getuid()}/{name} has a process, unknown owner: "
                                 f"{pid}; not booted out")
            unloaded = self._jobs.unload(name, wait_pending=name == label)
            if name != label:
                self.files.remove(self._dir / f"{name}.plist", missing_ok=True)
            if not unloaded:
                raise HerdrError("server_start", f"gui/{os.getuid()}/{name} is still loaded after a failed bootout; "
                                 f"{label} not installed")
        env = self._env()
        home = env["HOME"]
        env["PATH"] = f"/opt/homebrew/bin:{home}/.local/bin:" + env.get("PATH", "/usr/bin:/bin")
        job = {"Label": label, "ProgramArguments": [self._herdr, "server", "--session", self.session],
                   "EnvironmentVariables": env, "StandardInPath": "/dev/null", "StandardOutPath": logfile or "/dev/null",
                   "StandardErrorPath": logfile or "/dev/null", "WorkingDirectory": str(home),
                   "RunAtLoad": True, "ProcessType": "Interactive"}
        path = self._dir / f"{label}.plist"
        self.files.write_atomic(path, plistlib.dumps(job), mode=0o600)
        result = self._jobs.install(path)
        if not result.installed:
            raise HerdrError("server_start", result.reason.removeprefix("launchctl bootstrap failed: "))

    def workspaces(self):
        return self._call("workspace", "list").get("workspaces", [])

    def workspace_create(self, cwd, label, env=None):
        args = ["--cwd", cwd, "--label", label, "--no-focus"]
        for key, value in (env or {}).items():
            args.extend(("--env", f"{key}={value}"))
        return self._call("workspace", "create", *args)

    def workspace_close(self, workspace):
        self._call("workspace", "close", workspace)

    def tabs(self, workspace):
        return self._call("tab", "list", "--workspace", workspace).get("tabs", [])

    def tab_create(self, workspace, cwd, label):
        return self._call("tab", "create", "--workspace", workspace, "--cwd", cwd, "--label", label, "--no-focus")

    def tab_rename(self, tab, label):
        self._call("tab", "rename", tab, label)

    def panes(self, workspace=None):
        args = ["--workspace", workspace] if workspace else []
        return self._call("pane", "list", *args).get("panes", [])

    def pane_split(self, pane, direction, cwd):
        return self._call("pane", "split", pane, "--direction", direction, "--cwd", cwd, "--no-focus")

    def pane_move(self, pane: str, tab: str) -> dict:
        return self._call("pane", "move", pane, "--tab", tab, "--split", "right", "--no-focus")["move_result"]

    def pane_rename(self, pane, label):
        self._call("pane", "rename", pane, label)

    def pane_run(self, pane, command):
        self._call("pane", "run", pane, command)

    def pane_metadata(self, pane, source, display=None, tokens=None):
        args = [pane, "--source", source]
        if display:
            args.extend(("--display-agent", display))
        for key, value in (tokens or {}).items():
            args.extend(("--clear-token", key) if value in (None, "") else ("--token", f"{key}={value}"))
        self._call("pane", "report-metadata", *args)

    def pane_close(self, pane):
        self._call("pane", "close", pane)

    def agents(self):
        return self._call("agent", "list").get("agents", [])

    def agent_get(self, target):
        return self._call("agent", "get", target).get("agent", {})

    def _foreground_leader(self, target):
        # A malformed success must abort the tick. Only a reported herdr error is a refusal.
        pane = self.agent_get(target)["pane_id"]
        info = self._call("pane", "process-info", "--pane", pane)["process_info"]
        pid = info.get("foreground_process_group_id")
        return (None if pid == info.get("shell_pid") else pid), info

    def agent_process(self, target):
        pid, info = self._foreground_leader(target)
        if pid is None:
            return {"pid": None, "birth": None, "argv": []}
        argv = next((p.get("argv", []) for p in info.get("foreground_processes", []) if p.get("pid") == pid), [])
        return {"pid": pid, "birth": self.proc.birth(pid), "argv": argv}

    def agent_identity(self, target):
        pid, _ = self._foreground_leader(target)
        return {"pid": pid, "birth": self.proc.birth(pid) if pid is not None else None}

    def agent_rename(self, target, name):
        self._call("agent", "rename", target, name)

    def agent_prompt(self, target, text, wait=False):
        self._call("agent", "prompt", target, text, *(["--wait"] if wait else []))

    def agent_send_keys(self, target, *keys, by_pane=False):
        self._call("pane" if by_pane else "agent", "send-keys", target, *keys)

    def agent_type(self, target, text):
        pane = self.agent_get(target)["pane_id"]
        self._call("pane", "send-text", pane, text)
        return pane

    def agent_read(self, target, lines=60):
        return self._call("agent", "read", target, "--source", "recent-unwrapped", "--lines", lines, raw=True)

    def agent_screen(self, target, lines=40):
        return self._call("agent", "read", target, "--source", "visible", "--lines", lines, "--format", "ansi", raw=True)

    def notify(self, title, body="", *, detached=False):
        if self._plugin:
            self.proc.run([self._herdr, "notification", "show", title, "--body", body], stdin=None)
            return
        if detached:
            self.proc.spawn_detached([self._herdr, "notification", "show", title, "--body", body,
                                      "--sound", "request"], env=self._env(detached=True))
            return
        try:
            self._call("notification", "show", title, "--body", body, "--sound", "request")
        except HerdrError:
            pass

    def _window(self, *args):
        try:
            return self.proc.run([self._tmux, "-L", self._socket, *args], env=self._env())
        except ProcessError as exc:
            raise TmuxError(str(exc)) from exc

    def _terminal_start(self, args, session, tab):
        if not self._use_terminal or not self._window("list-sessions").returncode:
            return False, None
        command = shlex.join([self._tmux, "-L", self._socket, *args]).replace('\\', '\\\\').replace('"', '\\"')
        script = f'tell application "Terminal" to do script "{command}; exit"'
        try:
            failed = self.proc.run(["osascript", "-e", script], env=self._env()).returncode
        except ProcessError:
            failed = True
        if failed:
            return False, (f"Terminal could not be scripted to start tmux for {session}; starting it detached, "
                           "at a background process's priority")
        for _ in range(240):
            if not self._window("has-session", "-t", f"={session}").returncode:
                return True, None
            self.clock.sleep(0.25)
        result = self._window("has-session", "-t", f"={session}")
        if result.returncode:
            raise TmuxError(f"tmux could not start {tab} in {session}: Terminal ran the start, but no session "
                            f"{session} after 60 s ({result.error_text().strip()})")
        return True, None

    def start_window(self, session, tab, script):
        cmd = f"/bin/bash -l {shlex.quote(script)}"
        fresh = bool(self._window("has-session", "-t", f"={session}").returncode)
        started, warning = False, None
        if fresh:
            args = ["new-session", "-d", "-s", session, "-n", tab, "-x", "220", "-y", "60", cmd]
            started, warning = self._terminal_start(args, session, tab)
        else:
            args = ["new-window", "-d", "-t", f"={session}:", "-n", tab, cmd]
        if not started and (result := self._window(*args)).returncode:
            raise TmuxError(f"tmux could not start {tab} in {session}: {result.error_text().strip()}")
        if fresh:
            self._window("set-option", "-g", "mouse", "on")
            for table in ("copy-mode", "copy-mode-vi"):
                for key in ("MouseDragEnd1Pane", "Enter"):
                    self._window("bind-key", "-T", table, key, "send-keys", "-X", "copy-pipe-and-cancel", "pbcopy")
        for option in ("automatic-rename", "allow-rename"):
            self._window("set-option", "-w", "-t", f"={session}:{tab}", option, "off")
        return warning

    def live_tabs(self):
        r = self._window("list-windows", "-a", "-F", "#{session_name}|#{window_index}|#{pane_dead}|#{window_name}")
        if r.returncode:
            error = r.error_text()
            if "no server running" in error or ("error connecting to" in error and
                    ("No such file or directory" in error or "Connection refused" in error)):
                return {}
            raise TmuxError(f"tmux list-windows -a: exit {r.returncode}, stderr {error.strip()!r}")
        tabs = {}
        for line in r.text().splitlines():
            fields = line.split("|", 3)
            if len(fields) != 4:
                raise TmuxError(f"tmux list-windows -a: unparseable line {line!r}")
            session, index, dead, name = fields
            if dead != "1":
                tabs[name] = f"={session}:{index}"
        return tabs

    def window_attached(self, session):
        return bool(self._window("list-clients", "-t", f"={session}").text().strip())

    def window_pane(self, target):
        r = self._window("display-message", "-p", "-t", target, "#{pane_id} #{pane_pid}")
        fields = r.text().split()
        if r.returncode or len(fields) != 2 or not fields[1].isdigit():
            raise TmuxError(f"tmux display-message -t {target}: exit {r.returncode}, stdout {r.text().strip()!r}, "
                            f"stderr {r.error_text().strip()!r}")
        return fields[0], int(fields[1])

    def type_line(self, target, line):
        if line:
            typed = self._window("send-keys", "-t", target, "-l", line)
            if typed.returncode:
                raise TmuxError(typed.error_text().strip())
            self.clock.sleep(0.5)
        sent = self._window("send-keys", "-t", target, "Enter")
        if sent.returncode:
            raise TmuxError(sent.error_text().strip())
