"""The runtime: a team's sessions in herdr, and the loop that runs them.

One herdr workspace per team: a `staff` tab (the orchestrator, assistants, and the codeteam2
daemon) and one tab per lane. Each session lives in a pane labelled with its herdr agent name.

The loop (`codeteam2 run`) reads every session's real state from herdr each tick and acts on
facts instead of guesses:
- a message is delivered (herdr `agent prompt`) only when its recipient is idle or done, one
  per turn, never into a blocked agent (herdr refuses that itself as well);
- a lane with mail that is not running is started, up to the lane cap; at the cap, a lane that
  has been idle longer than swap_idle_min with nothing waiting is sent /exit to make room;
- an agent blocked longer than blocked_alert_min is reported to the orchestrator (and Bob gets a
  herdr notification), once per episode.
`plan()` holds those rules as a pure function, so they are tested without herdr.
"""
import datetime as dt
import fcntl
import time
import traceback

from .herdr import Herdr, HerdrError
from .store import RUNTIME, Store
from .team import CODETEAM2, Session, Team

READY = ("idle", "done")
START_GRACE_S = 120          # a session started this recently is not started again
TURN_GRACE_S = 25            # after a delivery, wait this long for the turn to show before the next


def ts():
    return time.time()


def plan(sessions, status, pending, st, now, cap, swap_idle_min, blocked_alert_min):
    """sessions: [(key, kind)]; status: key -> absent|idle|done|working|blocked|unknown;
    pending: key -> [(mid, ts_epoch)] oldest first; st: key -> dict (state_since, starting_at,
    delivered_at, awaiting_turn, alerted). Returns actions: ("start", key), ("deliver", key, mid),
    ("stop", key), ("alert", key, minutes)."""
    acts = []
    kinds = dict(sessions)
    g = lambda k, f, d=None: st.get(k, {}).get(f, d)
    starting = {k for k in kinds if status.get(k) == "absent" and now - (g(k, "starting_at") or 0) < START_GRACE_S}

    # Staff with mail and not running: start (no cap).
    for k, kind in sessions:
        if kind == "staff" and status.get(k) == "absent" and pending.get(k) and k not in starting:
            acts.append(("start", k))

    # Lanes: wake by oldest mail, up to the cap; at the cap, make room once per tick.
    awake = [k for k, kind in sessions if kind == "lane" and (status.get(k, "absent") != "absent" or k in starting)]
    # A lane waits for a start when it has mail, or when someone asked for it (`codeteam2 launch`).
    def first(k):
        return pending[k][0][1] if pending.get(k) else g(k, "wake_requested")
    waiting = sorted((first(k), k) for k, kind in sessions
                     if kind == "lane" and status.get(k) == "absent" and k not in starting
                     and (pending.get(k) or g(k, "wake_requested")))
    n_awake = len(awake)
    stopped = False
    for _, k in waiting:
        if n_awake < cap:
            acts.append(("start", k))
            n_awake += 1
        elif not stopped:
            victims = sorted((g(v, "state_since", now), v) for v in awake
                             if status.get(v) in READY and not pending.get(v)
                             and now - g(v, "state_since", now) >= swap_idle_min * 60)
            if victims:
                acts.append(("stop", victims[0][1]))
                stopped = True

    # Deliveries: one per turn, only to a ready session.
    for k in kinds:
        s = status.get(k)
        if s in READY and pending.get(k):
            if g(k, "awaiting_turn") and now - (g(k, "delivered_at") or 0) < TURN_GRACE_S:
                continue
            acts.append(("deliver", k, pending[k][0][0]))

    # Blocked too long: say so once.
    for k in kinds:
        if status.get(k) == "blocked" and not g(k, "alerted"):
            mins = (now - g(k, "state_since", now)) / 60
            if mins >= blocked_alert_min:
                acts.append(("alert", k, round(mins, 1)))
    return acts


class Runtime:
    def __init__(self, team: Team, log=print):
        self.team = team
        self.log = log
        self.herdr = Herdr(team.herdr_session)
        self.store = Store(team.dir / "messages.db", team.dir / "messages.log")

    # ------------------------------------------------------------------ layout
    def workspace(self, create=True):
        for w in self.herdr.workspaces():
            if w.get("label") == self.team.product:
                return w["workspace_id"]
        if not create:
            return None
        res = self.herdr.workspace_create(str(self.team.t.root), self.team.product)
        self.herdr.tab_rename(res["tab"]["tab_id"], "staff")
        return res["workspace"]["workspace_id"]

    def panes_by_label(self, ws):
        return {p.get("label"): p for p in self.herdr.panes(ws) if p.get("label")}

    def ensure_pane(self, s: Session, ws=None):
        ws = ws or self.workspace()
        panes = self.panes_by_label(ws)
        if s.agent in panes:
            return panes[s.agent]["pane_id"]
        tabs = {t.get("label"): t for t in self.herdr.tabs(ws)}
        if s.kind == "lane":
            res = self.herdr.tab_create(ws, str(s.cwd), s.key)
            pane = res["root_pane"]["pane_id"]
        else:
            staff = tabs.get("staff")
            if not staff:
                staff = self.herdr.tab_create(ws, str(self.team.t.root), "staff")["tab"]
            in_tab = [p for p in self.herdr.panes(ws) if p.get("tab_id") == staff["tab_id"]]
            free = [p for p in in_tab if not p.get("label")]
            if free:
                pane = free[0]["pane_id"]
            else:
                anchor = in_tab[-1]["pane_id"]
                pane = self.herdr.pane_split(anchor, "right" if len(in_tab) % 2 else "down", str(s.cwd))["pane"]["pane_id"]
        self.herdr.pane_rename(pane, s.agent)
        return pane

    def ensure_daemon_pane(self, ws=None):
        """The loop runs in a pane of the staff tab, so it is visible next to the sessions it runs."""
        ws = ws or self.workspace()
        label = f"{self.team.product}-codeteam2"
        panes = self.panes_by_label(ws)
        if label in panes:
            return panes[label]["pane_id"], False
        staff = {t.get("label"): t for t in self.herdr.tabs(ws)}.get("staff")
        in_tab = [p for p in self.herdr.panes(ws) if staff and p.get("tab_id") == staff["tab_id"]]
        anchor = in_tab[0]["pane_id"] if in_tab else self.herdr.tab_create(ws, str(self.team.t.root), "staff")["root_pane"]["pane_id"]
        pane = self.herdr.pane_split(anchor, "down", str(self.team.t.root))["pane"]["pane_id"]
        self.herdr.pane_rename(pane, label)
        return pane, True

    # ------------------------------------------------------------------ state
    def observe(self, ws):
        """key -> (status, pane_id). status is herdr's agent_status, or absent."""
        panes = self.panes_by_label(ws)
        agents = {a["pane_id"]: a for a in self.herdr.agents() if a.get("workspace_id") == ws}
        out = {}
        for s in self.team.sessions():
            p = panes.get(s.agent)
            if not p:
                out[s.key] = ("absent", None)
                continue
            a = agents.get(p["pane_id"])
            if not a:
                out[s.key] = ("absent", p["pane_id"])
                continue
            if a.get("name") != s.agent:
                try:
                    self.herdr.agent_rename(p["pane_id"], s.agent)
                except HerdrError as e:
                    self.log(f"rename {s.key}: {e}")
            out[s.key] = (a.get("agent_status", "unknown"), p["pane_id"])
        return out

    # ------------------------------------------------------------------ actions
    def start(self, s: Session, st, resume=False):
        ws = self.workspace()
        pane = self.ensure_pane(s, ws)
        sid = st.get(s.key, {}).get("sid") if resume else None
        script, sid = self.team.write_launch_script(s, resume_sid=sid)
        self.herdr.pane_run(pane, f"bash {script}")
        rec = st.setdefault(s.key, {})
        rec.update({"sid": sid, "starting_at": ts(), "awaiting_turn": False, "alerted": False, "wake_requested": None})
        self.log(f"start {s.display} in {pane}{' (resume)' if resume else ''}")

    def stop(self, s: Session, st):
        try:
            self.herdr.agent_prompt(s.agent, "/exit")
            self.log(f"stop {s.display} (/exit)")
        except HerdrError as e:
            self.log(f"stop {s.display}: {e}")

    def message_text(self, s: Session, m):
        if m["kind"] == RUNTIME:
            return m["body"]
        say = f"{CODETEAM2} say {self.team.t.manifest} general {s.display} ANSWER {m['sender']}"
        return (f"[codeteam] {m['kind']} #{m['id']} from {m['sender']} to {m['recipient']}:\n{m['body']}\n"
                f"(Reply or report with: {say} \"<text>\")")

    def deliver(self, s: Session, mid, st):
        m = self.store.get(mid)
        try:
            self.herdr.agent_prompt(s.agent, self.message_text(s, m))
        except HerdrError as e:
            self.store.mark(mid, "held", e.code)
            self.log(f"deliver #{mid} to {s.display}: held ({e.code})")
            return
        self.store.mark(mid, "delivered")
        rec = st.setdefault(s.key, {})
        rec.update({"delivered_at": ts(), "awaiting_turn": True})
        self.log(f"deliver #{mid} {m['kind']} to {s.display}")

    def alert(self, s: Session, mins, st):
        st.setdefault(s.key, {})["alerted"] = True
        text = f"{s.display} has been blocked for {mins} min (a question or permission dialog in its pane)."
        self.herdr.notify(f"codeteam {self.team.product}: {s.display} blocked", text)
        if s.key != "orc":
            self.store.add("general", "codeteam", "NOTE", self.team.t.orc_name(), "orc",
                           text + f" Look at it with: herdr agent read {s.agent} (HERDR_SESSION={self.team.herdr_session}).")
        self.log(f"alert: {text}")

    # ------------------------------------------------------------------ the loop
    def tick(self):
        ws = self.workspace()
        obs = self.observe(ws)
        st = self.team.load_state()
        now = ts()
        status = {k: v[0] for k, v in obs.items()}
        for k, s in status.items():
            rec = st.setdefault(k, {})
            if rec.get("status") != s:
                rec.update({"status": s, "state_since": now})
                if s in ("working", "blocked"):
                    rec["awaiting_turn"] = False
                if s != "blocked":
                    rec["alerted"] = False
        pending = {}
        for m in self.store.pending():
            t = dt.datetime.fromisoformat(m["ts"]).timestamp()
            pending.setdefault(m["target"], []).append((m["id"], t))
        sessions = {s.key: s for s in self.team.sessions()}
        acts = plan([(k, s.kind) for k, s in sessions.items()], status, pending, st, now,
                    self.team.cap, self.team.swap_idle_min, self.team.blocked_alert_min)
        for a in acts:
            s = sessions[a[1]]
            try:
                if a[0] == "start":
                    self.start(s, st, resume=bool(st.get(s.key, {}).get("sid")) and bool(self.team.cfg.get("resume", False)))
                elif a[0] == "deliver":
                    self.deliver(s, a[2], st)
                elif a[0] == "stop":
                    self.stop(s, st)
                elif a[0] == "alert":
                    self.alert(s, a[2], st)
            except HerdrError as e:
                self.log(f"{a[0]} {s.display}: {e}")
        self.team.save_state(st)
        return acts, status

    def run(self, once=False):
        lock = open(self.team.dir / "run.lock", "w")
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("codeteam2 run: another loop is already running for this team")
        self.herdr.ensure_server(str(self.team.dir / "herdr-server.log"))
        last = None
        while True:
            try:
                acts, status = self.tick()
                line = " ".join(f"{k}={v}" for k, v in sorted(status.items()))
                if line != last or acts:
                    self.log(f"state: {line}" + (f" | actions: {acts}" if acts else ""))
                    last = line
                (self.team.dir / "heartbeat").write_text(str(int(ts())))
            except Exception as e:      # the loop keeps going; the error is logged
                self.log(f"tick error: {type(e).__name__}: {e}\n{traceback.format_exc(limit=3)}")
            if once:
                return
            time.sleep(self.team.poll_s)
