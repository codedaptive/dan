import copy
import datetime as dt

from dan.model.errors import HerdrError, TerminalError
from dan.model.mail import FLAG_NO_WAKE
from dan.policy.at_input import AT_INPUT
from dan.policy.turn_statuses import TURN_STATUSES
from dan.ports.team import AgentCheck
from dan.team.check_agents import check_agents
from dan.transcripts.prompts import prompt_names

from .clean_idle_lane import clean_idle_lane
from .constants import GATHER_S, WARM_S
from .exited_idle_lanes import exited_idle_lanes
from .last_turn_end import last_turn_end
from .late_exit_dialog import late_exit_dialog
from .pending_request import pending_request
from .plan import plan
from .recovery_clear import observe_clear
from .recovery_evidence import record_verified_turn_start
from .recovery_no_turn import _recovery_kinds, clear_recovery_no_turn
from .recovery_turn import compaction_recovery, recovery_turn, retire_delivery
from .refresh_in_progress import refresh_in_progress, tracked_recovery
from .restart_marked import restart_marked
from .runtime_deliver import _thread_id
from .settle_startup_mail import settle_startup_mail
from .start_or_hold import start_or_hold
from .tabs_in_use import tabs_in_use
from .timed_wake_sent import timed_wake_sent
from .transcript_scan import _transcript_scan
from .turn_source import TurnSource


def _clear_binding(rt, s, rec: dict) -> None:
    """Remove the codex-binding cause once the current start's thread record matches and no startup recovery is
    pending. It releases no held mail."""
    if ("codex-binding" in _recovery_kinds(rec) and not rec.get("recovery_pending")
            and rec.get("start_id") is not None and getattr(s, "harness", "claude") == "codex"
            and _thread_id(rt, s, rec) is not None):
        clear_recovery_no_turn(rec, "codex-binding")
        if "no_turn" not in rec:
            rt.log(f"{s.key}: no-turn episode over: the current start's Codex thread record appeared")


def _record_ordinary_turn(rt, key: str, rec: dict) -> None:
    """Record an ended turn's start from its transcript and forget the mail it proves, unless a recovery turn is still
    unproven."""
    if not (rec.get("recovery_pending") or rec.get("recovery_compaction") or tracked_recovery(rt, rec)):
        record_verified_turn_start(rt, key, rec)
        retire_delivery(rt, key, rec)


def tick(self):
    self.waited = 0
    st = self.team.load_state()
    base = copy.deepcopy(st)
    now = self.clock.now()
    events = self.seat_events()
    obs = self.seat_states(st, now, events)
    if self.terminals is not None:
        self.watch_events(st, events)
    status = {k: v[0] for k, v in obs.items()}
    self.name_tabs(tabs_in_use(self.team, obs, loop=True), tick=True)
    ended = set()
    for k, s in status.items():
        rec = st.setdefault(k, {})
        _, address, seq, turn, _ = obs[k]
        if rec.get("awaiting_turn") and seq is not None and rec.get("delivered_seq") is not None \
                and seq > rec["delivered_seq"]:
            rec["awaiting_turn"] = False
            rec["first_turn_seen"] = True
        rec["seq"] = seq
        loaded = base.get(k, {})
        turn_before = loaded.get("turn") if loaded.get("turn_of") == address else None
        if turn and not rec.get("first_turn_seen"):
            rec.update({"first_turn_seen": True, "awaiting_turn": False})
        was = rec.get("status")
        turned = s != "absent" and turn_before is not None and turn > turn_before
        if turned and rec.get("awaiting_turn"):
            rec["awaiting_turn"] = False
            rec["first_turn_seen"] = True
        first = k not in self.seen
        episode = rec.get("no_turn")
        fenced = "recovery" in (episode or {})
        why = None if fenced else "loop started" if first else \
            f"status {was} -> {s}" if was is not None and was != s else "completed a turn" if turned else None
        if why is None and episode and not fenced:
            if seq is not None and episode.get("seq") is not None and seq != episode["seq"]:
                why = f"state_change_seq {episode['seq']} -> {seq}"
            else:
                p = self.transcript(rec)
                _, prompt, prompt_text = _transcript_scan(self.files, p) if p else ("?", None, None)
                if prompt is not None and (episode.get("prompt") is None or prompt > episode["prompt"]):
                    why = "a [codeteam] prompt ran in its transcript"
                elif p and (last_turn_end(self.files, p) or 0) > (episode.get("since") or 0):
                    why = "a turn ended in its transcript"
        if why:
            if why == "a [codeteam] prompt ran in its transcript":
                named = [m["id"] for m in self.store.pending(k, held=True)
                         if m["state"] == "held" and prompt_names(prompt_text, m)]
                if named:
                    settled = self.store.settle_held(k, named, "delivered: its prompt ran in the transcript")
                    rec.update(timed_wake_sent(rec, settled, now))
                    self.log(f"{k}: {', '.join('#%d' % m for m in settled)} delivered by the prompt that ran "
                             "in its transcript")
            back = self.store.release(k, f"released: {why}")
            if back:
                self.log(f"{k}: {why}; held {', '.join('#%d' % m for m in back)} back in the queue")
            if episode:
                rec.pop("no_turn", None)
                self.log(f"{k}: no-turn episode over: {why}")
        observe_clear(self, k, rec, s)
        if rec.get("recovery_pending"):
            recovery_turn(self, k, rec, s, now)
        self.seen.add(k)
        if s == "working" or turned:
            rec["worked_at"] = now
        if was != s:
            rec.update({"status": s, "state_since": now})
            if s in TURN_STATUSES:
                rec["awaiting_turn"] = False
                rec["first_turn_seen"] = True
                rec["api_error"] = None
            if s != "blocked":
                rec["alerted"] = False
            if s == "absent":
                rec["stopping_at"] = None
        if turned or was == "working" and s in AT_INPUT:
            self.record_turn(k, rec)
            _record_ordinary_turn(self, k, rec)
            ended.add(k)
        if s == "absent":
            rec.update({"view": None, "view_since": None, "view_alerted": False, "view_left": False,
                        "walk_keys": 0, "walk_capped": False})
        if s == "absent" or (was != s and s != "blocked"):
            rec.update({"prompt_since": None, "prompt_first_seen": None, "prompt_pending": None})
        settle_startup_mail(self, k, rec, s, turn_before, now)
        compaction_recovery(self, k, rec, s, now)
    self.ingest_v1_inboxes()
    sessions = {s.key: s for s in self.team.sessions()}
    held = {k for k in sessions if getattr(self.team, "held", lambda _k: False)(k)}
    for k in exited_idle_lanes(status, st):
        if k in sessions:
            clean_idle_lane(self.ports, self.team, sessions[k], self.log)
        st[k]["clean_on_exit"] = None
    for k, s in sessions.items():
        _clear_binding(self, s, st.get(k, {}))
        here = status.get(k, "absent")
        if here != "absent" and (here == "blocked" or st.get(k, {}).get("view")):
            try:
                self.screen_hold(s, st)
            except (HerdrError, TerminalError) as e:
                self.log(f"screen {s.display}: {e}")
    late_exit_dialog(self, sessions, status, st, now)
    for k, s in sessions.items():
        rec, here = st.get(k, {}), status.get(k)
        p = self.transcript(rec) if here == "working" and not rec.get("api_retry") else None
        retry = rec.get("api_retry") or p and pending_request(self.files, p, tail=65_536)
        for act, due in (
            ("model_switch", k in ended or (rec.get("model_switch") or {}).get("stop_due")),
            ("api_stall", rec.get("api_stall")), ("api_retry", retry), ("hung_helpers", here != "absent"),
        ):
            try:
                if due:
                    getattr(self, act)(s, st, here)
            except (HerdrError, TerminalError, OSError) as e:
                self.log(f"{act} {s.display}: {e}")
    between = set()
    for k in sessions:
        rec = st.get(k, {})
        if status.get(k) == "working" and k not in held and self.between_turns(k, rec, now):
            between.add(k)
        elif status.get(k) in AT_INPUT and rec.get("awaiting_turn"):
            self.prompt_ran(rec)
        if rec.get("refresh_mids") and not refresh_in_progress(self, rec):
            rec.pop("refresh_mids")
    if not (self.files.exists(self.team.dir / "down") or getattr(self.team, "halted", lambda: False)()):
        try:
            self.refresh_at_point(status, st, now, held, sessions, between)
        except Exception as e:
            self.log(f"refresh_at_point: {type(e).__name__}: {e}")
    pending = {}
    for m in self.store.pending():
        rec = st.get(m["target"], {})
        if rec.get("no_turn"):
            continue
        if rec.get("refresh_mids") and m["id"] not in rec["refresh_mids"]:
            continue
        if m["flags"] & FLAG_NO_WAKE and status.get(m["target"]) == "absent":
            continue
        t = dt.datetime.fromisoformat(m["ts"]).timestamp()
        pending.setdefault(m["target"], []).append((m["id"], t, m["kind"], m["ride"]))
    if not getattr(self.team, "cfg", {}).get("deliver_between_turns", True):
        between = {k for k in between if st[k].get("refresh_mids")}
    acts = plan([(k, s.kind) for k, s in sessions.items()], status, pending, st, now,
                self.team.cap, self.team.swap_idle_min, self.team.blocked_alert_min,
                gather_s=getattr(self.team, "gather_s", GATHER_S), warm_s=getattr(self.team, "warm_s", WARM_S),
                held=held, idle_exit_min=getattr(self.team, "idle_exit_min", 0),
                keep_awake=getattr(self.team, "keep_awake", lambda: set())(), between_turns=between)
    acts = restart_marked(list(sessions), status, pending, st, now, ended, held=held, acts=acts)
    if self.files.exists(self.team.dir / "down") or getattr(self.team, "halted", lambda: False)():
        acts = [a for a in acts if a[0] in ("confirm_exit", "alert")]
    waited = 0
    for a in acts:
        if a[0] not in ("alert", "starve") and self._waits():
            waited += 1
            continue
        s = sessions[a[1]]
        try:
            if a[0] == "start":
                start_or_hold(self, s, st, now)
            elif a[0] == "deliver":
                self.deliver(s, a[2], st)
            elif a[0] == "stop":
                self.stop(s, st, a[2] if len(a) > 2 else "asked")
            elif a[0] == "restart":
                if self.stop(s, st, a[2]):
                    st[s.key].pop("restart_pending", None)
                    st[s.key].pop("restart_marked_at", None)
                    st[s.key]["start_reason"] = "restart"
                    self.log(f"{s.display}: ended for its restart")
                elif a[3]:
                    self.deliver(s, a[3], st)
            elif a[0] == "alert":
                self.alert(s, a[2], st)
            elif a[0] == "starve":
                self.starve(s, a[2], a[3], st)
            elif a[0] == "confirm_exit":
                self.confirm_exit(s, st)
            elif a[0] == "redeliver":
                self.redeliver(s, a[2], st)
        except (HerdrError, TerminalError) as e:
            self.log(f"{a[0]} {s.display}: {e}")
    self.waited = waited
    if waited:
        self.log(f"{waited} action(s) wait for a fresh observation: this loop acted after its last observation")
    if not (self.files.exists(self.team.dir / "down") or getattr(self.team, "halted", lambda: False)()):
        idle = "idle_clear" if getattr(self.team, "idle_mode", "compact") == "clear" else "refresh_idle"
        try:
            getattr(self, idle)(status, pending, st, now, held, sessions)
        except Exception as e:
            self.log(f"{idle}: {type(e).__name__}: {e}")
        actions = AgentCheck(self.team, self.store, self.herdr, self.transcript, self.stop, self.log, self._waits)
        claude = {k: s for k, s in sessions.items() if not TurnSource.disabled(self, s, st.get(k, {}))}
        check_agents(self.files, self.ports.resume_turn(), actions, claude, status, st, now, held)
    self.patrol(status, st, now)
    self.timed_wake(st, now)
    self.disk_watch(st, now)
    self.backup(st, now)
    self.docs(status, st, now)
    self.docs_review(status, st, now)
    self.team.save_state(st, base)
    return acts, status
