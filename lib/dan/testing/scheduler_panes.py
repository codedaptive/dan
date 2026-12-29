"""Replay observations and keyboard responses captured from a running team."""
from dan.fakes.panes import FakePanes
from dan.model.errors import HerdrError


class FakeHerdr(FakePanes):
    """A herdr stand-in with one workspace, labelled agents and a readable, interactive screen."""

    def __init__(self, agents):
        from dan.testing import scheduler
        super().__init__(scheduler.clock)
        # This replay advances only when a test supplies another observation or action stamp.
        self.last_action = None
        self.metadata = []
        self.notified = self.notifications
        self.completions = {}
        self.status = dict(agents)          # agent name -> status
        self.pids = {name: 4100 + i for i, name in enumerate(agents)}
        self.births = {}
        self.refuse = None
        self.seqs = {}                      # agent name -> its state_change_seq (default 1)
        self.list_calls = 0
        self.get_calls = []
        self.pane_calls = []
        self.workspace_closes = []
        self.closed = []
        self.pane = None                    # a pane model: keys change self.screen as it answers
        self.reads = []
        self.fail_after_1 = None
        self.key_groups = []

    def _fails(self, call):
        if self.fail_after_1 == call and any(k == "1" for _, k in self.keys):
            raise HerdrError("pane gone")

    def agent_send_keys(self, target, *keys, by_pane=False):
        self.key_groups.append("pane" if by_pane else "agent")
        for k in keys:
            if k == "enter":
                self._fails("enter")
            self.keys.append((target, k))
            if self.pane:
                self.screen = self.pane.press(k)

    def workspaces(self):
        return [{"workspace_id": "w1", "label": "fake"}]

    def workspace_close(self, ws):
        self.workspace_closes.append(ws)

    def panes(self, ws=None):
        self.pane_calls.append(ws)
        return [{"pane_id": f"p-{n}", "label": n, "tab_id": "t1"} for n in self.status]

    def _agent_rows(self):
        return [{"pane_id": f"p-{n}", "workspace_id": "w1", "name": n, "agent_status": s,
                 "state_change_seq": self.seqs.get(n, 1),
                 "completion_seq": self.completions.get(n), "terminal_id": f"t-{n}"}
                for n, s in self.status.items() if s != "absent"]

    def agents(self):
        self.list_calls += 1
        return self._agent_rows()

    def agent_get(self, target):
        self.get_calls.append(target)
        for row in self._agent_rows():
            if row["pane_id"] == target:
                return row
        raise HerdrError("agent_not_found")

    def agent_identity(self, target):
        return {"pid": self.pids[target], "birth": self.births.get(target)}

    def agent_prompt(self, target, text, **_):
        if self.refuse:
            raise HerdrError(self.refuse)
        self.prompts.append((target, text))

    def agent_type(self, target, text):
        if self.refuse:
            raise HerdrError(self.refuse)
        pane = next((row["pane_id"] for row in self._agent_rows() if target in (row["name"], row["pane_id"])), None)
        if pane is None:
            raise HerdrError("agent_not_found")
        self.typed.append((target, text))
        self.screen = (self.screen or "") + text
        return pane

    def pane_metadata(self, *a, **k):
        # Every sidebar update, as (args, kwargs): tests read the tokens sent for a pane.
        self.metadata.append((a, k))
        return {}

    def agent_rename(self, *a):
        return {}

    screen = None

    def _next_read(self):
        self._fails("read")
        return self.reads.pop(0) if self.reads else self.screen

    def agent_screen(self, target, lines=40):
        return self._next_read()

    def agent_read(self, target, lines=60):
        if self.status.get(target.removeprefix("p-")) == "blocked":
            raise HerdrError("agent_blocked")
        return self._next_read() or ""

    def pane_run(self, pane, command):
        self.runs.append((pane, command))
        name = pane.removeprefix("p-")
        if name in self.status:
            self.births[name] = self.clock.now()

    pane_rename = agent_rename

    def pane_close(self, pane):
        self.closed.append(pane)
        return {}


def owned(herdr, st, key):
    st[key]["identity"] = herdr.agent_identity(key)


def seed_owned(herdr, team):
    st = team.load_state()
    for session in team.sessions():
        herdr.births[session.agent] = 1000.0
        st.setdefault(session.key, {})
        owned(herdr, st, session.key)
    team.save_state(st)
