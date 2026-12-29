"""In-memory layout, foreground agents, screens, and tmux windows."""
import re
from copy import deepcopy
from itertools import count

from dan.fakes.clock import FakeClock
from dan.model.errors import HerdrError, TmuxError


class FakePanes:
    def __init__(self, clock: FakeClock, running=True):
        self.clock = clock
        self.running = running
        self.launcher_available = True
        self.last_action = 0.0
        self._ids = count(1)
        self._workspaces = {}
        self._tabs = {}
        self._panes = {}
        self._agents = {}
        self.processes = {}
        self.screens = {}
        self.metadata = {}
        self.runs = []
        self.keys = []
        self.prompts = []
        self.typed = []
        self.notifications = []
        self.windows = {}
        self.attached = set()
        self.lines = []

    def _check(self, mutate=False):
        if mutate:
            self.clock.sleep(0.001)
            self.last_action = self.clock.monotonic()
        if not self.running:
            raise HerdrError("exit", "herdr server is stopped")

    def server_running(self):
        return self.running

    def ensure_server(self, logfile=None):
        if not self.running and not self.launcher_available:
            raise HerdrError("server_start", "no launchd service configured")
        started = not self.running
        self.running = True
        return started

    def _item(self, items, key, kind, mutate=False):
        self._check(mutate)
        if key not in items:
            raise HerdrError(kind + "_not_found", key)
        return items[key]

    def workspaces(self):
        self._check()
        return deepcopy(list(self._workspaces.values()))

    def workspace_create(self, cwd, label, env=None):
        self._check(True)
        wid = f"w{next(self._ids)}"
        self._workspaces[wid] = {"workspace_id": wid, "cwd": cwd, "label": label, "env": dict(env or {})}
        return dict(workspace=deepcopy(self._workspaces[wid]), **self.tab_create(wid, cwd, ""))

    def workspace_close(self, workspace):
        self._item(self._workspaces, workspace, "workspace", True)
        for pane in self.panes(workspace):
            self.pane_close(pane["pane_id"])
        self._tabs = {k: t for k, t in self._tabs.items() if t["workspace_id"] != workspace}
        del self._workspaces[workspace]

    def tabs(self, workspace):
        self._item(self._workspaces, workspace, "workspace")
        return [t.copy() for t in self._tabs.values() if t["workspace_id"] == workspace]

    def _new_pane(self, tab, cwd):
        pane = f"{tab['workspace_id']}:p{next(self._ids)}"
        self._panes[pane] = {"pane_id": pane, "workspace_id": tab["workspace_id"], "tab_id": tab["tab_id"],
                                 "cwd": cwd, "label": "", "terminal_id": f"term-{pane}"}
        return self._panes[pane].copy()

    def tab_create(self, workspace, cwd, label):
        self._item(self._workspaces, workspace, "workspace", True)
        tid = f"t{next(self._ids)}"
        tab = self._tabs[tid] = {"tab_id": tid, "workspace_id": workspace, "label": label}
        return {"tab": tab.copy(), "root_pane": self._new_pane(tab, cwd)}

    def tab_rename(self, tab, label):
        self._item(self._tabs, tab, "tab", True)["label"] = label

    def panes(self, workspace=None):
        self._check()
        return [p.copy() for p in self._panes.values() if workspace is None or p["workspace_id"] == workspace]

    def pane_split(self, pane, direction, cwd):
        anchor = self._item(self._panes, pane, "pane", True)
        return {"pane": self._new_pane(anchor, cwd)}

    def pane_move(self, pane: str, tab: str) -> dict:
        row = self._item(self._panes, pane, "pane", True)
        target = self._item(self._tabs, tab, "tab")
        source = row["tab_id"]
        if source == tab:
            return {"changed": False, "pane": row.copy(), "previous_tab_id": source}
        row.update(tab_id=tab, workspace_id=target["workspace_id"])
        result = {"changed": True, "pane": row.copy(), "previous_tab_id": source}
        if not any(p["tab_id"] == source for p in self._panes.values()):
            del self._tabs[source]
            result["closed_tab_id"] = source
        return result

    def pane_rename(self, pane, label):
        self._item(self._panes, pane, "pane", True)["label"] = label

    def pane_run(self, pane, command):
        self._item(self._panes, pane, "pane", True)
        self.runs.append((pane, command))
        self.screens[pane] = self.screens.get(pane, "") + command + "\n"

    def pane_metadata(self, pane, source, display=None, tokens=None):
        self._item(self._panes, pane, "pane")
        values = self.metadata.setdefault((pane, source), {})
        if display:
            values["display"] = display
        for key, value in (tokens or {}).items():
            if value in (None, ""):
                values.pop(key, None)
            else:
                values[key] = str(value)

    def pane_close(self, pane):
        row = self._item(self._panes, pane, "pane", True)
        for table in (self._panes, self._agents, self.processes, self.screens):
            table.pop(pane, None)
        self.metadata = {k: v for k, v in self.metadata.items() if k[0] != pane}
        if not any(p["tab_id"] == row["tab_id"] for p in self._panes.values()):
            del self._tabs[row["tab_id"]]

    def attach_agent(self, pane, name, *, status="idle", screen="", pid=None, birth=None, argv=()):
        row = self._item(self._panes, pane, "pane")
        row.update(agent="claude", agent_status=status)
        self._agents[pane] = dict(row, name=name, state_change_seq=1, completion_seq=0)
        self.screens[pane] = screen
        self.processes[pane] = {"pid": pid, "birth": birth, "argv": list(argv)}

    def agents(self):
        self._check()
        return [a.copy() for a in self._agents.values()]

    def _agent(self, target, mutate=False):
        self._check(mutate)
        for row in self._agents.values():
            if target in (row["pane_id"], row["name"]):
                return row
        raise HerdrError("agent_not_found", target)

    def agent_get(self, target):
        return self._agent(target).copy()

    def agent_process(self, target):
        return deepcopy(self.processes[self._agent(target)["pane_id"]])

    def agent_identity(self, target):
        process = self.agent_process(target)
        return {"pid": process["pid"], "birth": process["birth"]}

    def agent_rename(self, target, name):
        self._agent(target, True)["name"] = name

    def agent_prompt(self, target, text, wait=False):
        agent = self._agent(target, True)
        if agent["agent_status"] == "blocked":
            raise HerdrError("agent_blocked")
        self.prompts.append((target, text))
        self.screens[agent["pane_id"]] += text + "\n"
        agent["agent_status"] = "done" if wait else "working"
        agent["state_change_seq"] += 2 if wait else 1
        agent["completion_seq"] += int(wait)
        self._panes[agent["pane_id"]]["agent_status"] = agent["agent_status"]

    def agent_send_keys(self, target, *keys, by_pane=False):
        row = self._item(self._panes, target, "pane", True) if by_pane else self._agent(target, True)
        pane = row["pane_id"]
        for key in keys:
            self.keys.append((target, key))
            if key == "backspace":
                self.screens[pane] = self.screens.get(pane, "")[:-1]
            elif key == "enter" or len(key) == 1:
                self.screens[pane] = self.screens.get(pane, "") + ("\n" if key == "enter" else key)

    def agent_type(self, target, text):
        pane = self._agent(target, True)["pane_id"]
        self.typed.append((target, text))
        self.screens[pane] += text
        return pane

    def agent_screen(self, target, lines=40):
        text = self.screens[self._agent(target)["pane_id"]]
        return "".join(text.splitlines(keepends=True)[-lines:]) if lines else ""

    def agent_read(self, target, lines=60):
        return re.sub(r"\x1b\[[0-9;]*m", "", self.agent_screen(target, lines))

    def notify(self, title, body="", *, detached=False):
        if self.running:
            self.notifications.append((title, body))

    def start_window(self, session, tab, script):
        index = sum(w["session"] == session for w in self.windows.values())
        number = next(self._ids)
        self.windows[f"={session}:{index}"] = {"session": session, "tab": tab, "script": script,
                                                   "pane": f"%{number}", "pid": 1000 + number}

    def live_tabs(self):
        return {w["tab"]: target for target, w in self.windows.items() if not w.get("dead")}

    def window_attached(self, session):
        return session in self.attached

    def window_pane(self, target):
        for name, window in self.windows.items():
            if target in (name, window["pane"]):
                return window["pane"], window["pid"]
        raise TmuxError(f"tmux display-message -t {target}: no such pane")

    def type_line(self, target, line):
        pane, _ = self.window_pane(target)
        if line:
            self.clock.sleep(0.5)
        self.lines.append((pane, line))
