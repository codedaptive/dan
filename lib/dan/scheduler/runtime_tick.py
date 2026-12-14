"""Runtime.tick: one observation of the team and the actions it calls for.

Over 150 lines: tick is one function of 278 lines, and cutting it would move logic, so it
stays whole in this file."""
import copy
import datetime as dt

from dan.model.errors import HerdrError
from dan.model.mail import FLAG_NO_WAKE, RUNTIME
from dan.model.scheduler import READY, START_GRACE_S
from dan.policy.turn_since_start import TURN_STATUSES, turn_since_start
from dan.ports.team import AgentCheck
from dan.team.check_agents import check_agents
from dan.transcripts.prompts import prompt_names

from .capture_identity import capture_identity
from .clean_idle_lane import clean_idle_lane
from .constants import GATHER_S, WARM_S
from .exited_idle_lanes import exited_idle_lanes
from .last_turn_end import last_turn_end
from .pending_request import pending_request
from .plan import plan
from .recover_unknown_owner import recover_unknown_owner
from .refresh_in_progress import refresh_in_progress
from .restart_marked import restart_marked
from .start_or_hold import start_or_hold
from .transcript_scan import _transcript_scan

PANE_CLOSE_DELAY_S = 5    # after a stopped session exits, before its bare-shell pane is closed


def tick(self):
    self.waited = 0
    ws = self.workspace()
    obs = self.observe(ws)
    st = self.team.load_state()
    # A CLI write after this load survives save_state unless the tick changed the same field; then the tick's change
    # wins, except a later start, wake or stop. A stop record moves whole: disk's is taken if later than both the stop
    # this tick loaded and its own, or if changed (a start clears it) while the tick left its own as loaded.
    base = copy.deepcopy(st)
    now = self.clock.now()
    status = {k: v[0] for k, v in obs.items()}
    for k, s in status.items():
        rec = st.setdefault(k, {})
        seq = obs[k][2]
        # A turn shorter than one poll is missed by state alone: herdr's state_change_seq moving
        # since the delivery proves the turn happened (found on the fulcrum copy, 2026-10-24); any turn
        # completed on the same terminal since the last tick (`turned`, below) is counted as its turn too.
        if rec.get("awaiting_turn") and seq is not None and rec.get("delivered_seq") is not None \
                and seq > rec["delivered_seq"] + 0:
            rec["awaiting_turn"] = False
            rec["first_turn_seen"] = True
        rec["seq"] = seq
        done_n = obs[k][3] if len(obs[k]) > 3 else None
        term = obs[k][4] if len(obs[k]) > 4 else None
        done_before = rec.get("completion_seq") if rec.get("completion_term") == term else None
        if done_n is not None:
            # herdr counts completed turns per terminal: a session's first turn has run once its
            # terminal has completed more turns than when it was started there (a new terminal: 0).
            if rec.get("starting_at") and not rec.get("first_turn_seen") and turn_since_start(rec, done_n, term):
                rec["first_turn_seen"] = True
                rec["startup_mids"] = []
            rec.update({"completion_seq": done_n, "completion_term": term})
        was = rec.get("status")
        # Held mail waits for something to change for its session, and a recipient's no-turn episode
        # (rec["no_turn"], opened by redeliver) ends on the same changes: the loop starting
        # (this process's first sighting of it: held mail gets one more chance, so none is stranded by a
        # restart), its herdr status, a turn completed on the same terminal, and, for an open episode, its
        # state_change_seq moving from the recorded one (compared only when both are known), a [codeteam]
        # prompt in its transcript later than the recorded one, or a turn ending in its transcript after the
        # episode began (both read only for an open episode; a background lead keeps herdr at working, so its
        # count of completed turns does not move). If that
        # prompt ends the episode, held mail its headers name is delivered; the rest goes back in the queue.
        # Every other ending releases all held mail, and delivery resumes.
        # A session counts as seen only once settlement and release have returned: a release that raises
        # (sqlite "database is locked"; run() logs the tick error and carries on) is retried on the next tick,
        # so held mail for a lane whose status never changes is not stranded, and the episode is cleared
        # only after the release.
        turned = done_n is not None and done_before is not None and done_n > done_before
        # herdr stays at working through a background lead's turns, so a completed turn, not a status change,
        # is what counts a seat awaiting its turn as having taken the prompt: any completion since the last tick.
        if turned and rec.get("awaiting_turn"):
            rec["awaiting_turn"] = False
            rec["first_turn_seen"] = True
        first = k not in self.seen
        episode = rec.get("no_turn")
        why = "loop started" if first else \
            f"status {was} -> {s}" if was is not None and was != s else "completed a turn" if turned else None
        if why is None and episode:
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
                    self.log(f"{k}: {', '.join('#%d' % m for m in settled)} delivered by the prompt that ran "
                             "in its transcript")
            back = self.store.release(k, f"released: {why}")
            if back:
                self.log(f"{k}: {why}; held {', '.join('#%d' % m for m in back)} back in the queue")
            if episode:
                rec.pop("no_turn", None)
                self.log(f"{k}: no-turn episode over: {why}")
        self.seen.add(k)
        if s == "working" or turned:
            rec["worked_at"] = now          # the team's last work, for patrol's TEAM IDLE WITH WORK
        if was != s:
            rec.update({"status": s, "state_since": now})
            if s in TURN_STATUSES:
                rec["awaiting_turn"] = False
                rec["first_turn_seen"] = True
                rec["startup_mids"] = []
                rec["api_error"] = None
            if s != "blocked":
                rec["alerted"] = False
            if s == "absent":
                # It exited because codeteam stopped it: its pane, now a bare shell, goes a few seconds
                # later (Bob, 2026-10-29: they are clutter, and Claude's drawing leaves no scrollback).
                # A session that exits on its own keeps its pane, so whatever it printed can be read.
                if rec.get("stopping_at"):
                    rec["close_pane_at"] = now + PANE_CLOSE_DELAY_S
                rec["stopping_at"] = None
        # A turn's end: a finished turn goes to the machine-wide record (record_turn), and a working session that
        # turned ready is checked for a turn that ended on an API error (SPEC-api-retry-wait-2026-12-02 §2.1, §3.2).
        if turned or was == "working" and s in READY:
            self.record_turn(k, rec)
        if was == "working" and s in READY:
            self.check_api_error(k, rec)
        if s == "absent":
            # A session not running holds nothing: its view, walk (view_left, walk_keys, walk_capped), draft
            # and permission prompt (prompt_since, prompt_first_seen, prompt_pending) records clear on every tick it
            # is absent, not only on the change, so a state file saved already absent (an earlier loop) is cleared
            # too, and a later view starts a fresh walk count. show_in_herdr runs later in this tick, so the
            # sidebar's hold token goes too.
            rec.update({"view": None, "view_since": None, "view_alerted": False, "view_left": False,
                        "walk_keys": 0, "walk_capped": False, "draft_since": None, "draft_alerted": False,
                        "prompt_since": None, "prompt_first_seen": None, "prompt_pending": None})
        if rec.get("close_pane_at") and now >= rec["close_pane_at"] and not self._waits():
            self._close_exited_pane(k, rec, s, obs[k][1], now)
        # Recover delivered first-prompt mail only when no newer start owns it; dropped mail stays dropped.
        if rec.get("startup_mids") and s == "absent" and now - (rec.get("starting_at") or 0) >= START_GRACE_S:
            self._put_back_startup_mail(k, rec)
    self.ingest_v1_inboxes()
    pending = {}
    waiting_n = {}              # every message waiting per session, held too: for herdr's sidebar
    for m in self.store.pending(held=True):
        waiting_n[m["target"]] = waiting_n.get(m["target"], 0) + 1
        if m["state"] != "queued":
            continue            # held: it waits for a change in its session (released above), not for a tick
        if st.get(m["target"], {}).get("no_turn"):
            continue            # its recipient's no-turn episode is open: nothing is prompted to it until it
                                # ends above (still counted in waiting_n)
        if m["flags"] & FLAG_NO_WAKE and status.get(m["target"]) == "absent":
            continue            # a no-wake message (say --no-wake, a broadcast) waits for its session to run
        t = dt.datetime.fromisoformat(m["ts"]).timestamp()
        pending.setdefault(m["target"], []).append((m["id"], t, m["kind"], m["ride"]))
    sessions = {s.key: s for s in self.team.sessions()}
    held = {k for k in sessions if getattr(self.team, "held", lambda _k: False)(k)}
    capture_identity(self, sessions, status, st, now)
    recover_unknown_owner(self, sessions, status, st, now)
    # A lane ended for idleness (Runtime.stop's mark) gets its zone folder cleaned once herdr shows it gone, once.
    for k in exited_idle_lanes(status, st):
        if k in sessions:
            clean_idle_lane(self.ports, self.team, sessions[k], self.log)
        st[k]["clean_on_exit"] = None
    # plan skips a session recorded in a subagent's view or with a draft when it picks one to stop, and
    # without queued mail it gets no delivery, so nothing else reads its screen: read it here, before plan,
    # so the record follows the screen and clears when someone goes back to its main conversation or sends
    # or clears the text. A session with a pending stop (its /exit not yet confirmed) is read
    # too: herdr can show it working rather than blocked, and then plan never schedules confirm_exit, so its
    # exit dialog is answered by this read (screen_hold). A session herdr shows blocked, or recorded at a
    # permission prompt, is read too: a blocked session with no mail is never delivered to, so its permission
    # question is seen, timed and answered No by this read (screen_hold, Runtime.permission_no), unless the
    # identity check refuses the No (identity_refused): then it is timed again. When plan
    # delivers to it, deliver reads the screen again in the same tick. A session in an API retry episode, or one
    # herdr shows working whose transcript ends on an unanswered api-request, has its pane read by api_retry
    # (SPEC-api-retry-wait-2026-12-02 §1.2); an open stall (api_stall) and helpers (hung_helpers) read transcripts.
    for k, s in sessions.items():
        rec = st.get(k, {})
        if status.get(k) != "absent" and (status.get(k) == "blocked" or rec.get("prompt_since")
                                          or rec.get("view") or rec.get("draft_since")
                                          or rec.get("stopping_at") and not rec.get("exit_confirmed")):
            try:
                self.screen_hold(s, st)
            except HerdrError as e:
                self.log(f"screen {s.display}: {e}")
    for k, s in sessions.items():
        rec, here = st.get(k, {}), status.get(k)
        p = self.transcript(rec) if here == "working" and not rec.get("api_retry") else None
        # Every tick, every working session: a 64 KB tail holds an api-request record (a few KB) whole.
        retry = rec.get("api_retry") or p and pending_request(self.files, p, tail=65_536)
        for act, due in (("api_stall", rec.get("api_stall")), ("api_retry", retry), ("hung_helpers", here != "absent")):
            try:
                if due:
                    getattr(self, act)(s, st, here)
            except (HerdrError, OSError) as e:  # a file gone or unwritable is logged like herdr's error
                self.log(f"{act} {s.display}: {e}")
    # Compact mode's refresh at the hook's 70% point goes in before mail (SPEC-v2-idle-2026-11-28 §5.2), after the
    # screen pass above has brought view and draft up to date. Its commands join this tick's pending, so the filter
    # below holds the session's mail behind them and plan delivers the first one now rather than ending or swapping
    # the session.
    if getattr(self.team, "idle_mode", "compact") != "clear" and not (
            self.files.exists(self.team.dir / "down") or getattr(self.team, "halted", lambda: False)()):
        try:
            for k in self.refresh_at_point(status, st, now, held, sessions):
                known = {i[0] for i in pending.get(k, [])}
                pending.setdefault(k, []).extend(
                    (m["id"], dt.datetime.fromisoformat(m["ts"]).timestamp(), m["kind"], m["ride"])
                    for m in self.store.pending(k) if m["kind"] == RUNTIME and m["id"] not in known)
        except Exception as e:          # a refresh is an economy: it never stops the loop
            self.log(f"refresh_at_point: {type(e).__name__}: {e}")
    # While a refresh of the loop's is in progress, only its runtime commands are delivered, one per turn and only to
    # a session herdr shows ready (never between turns): the mail waits until the last command's turn has ended
    # (waiting_n still counts it). Once over, the record of its commands goes.
    refreshing = set()
    for k in [k for k in pending if st.get(k, {}).get("refresh_mids")]:
        if not refresh_in_progress(self, st[k]):
            st[k].pop("refresh_mids")
            continue
        refreshing.add(k)
        commands = [i for i in pending[k] if i[2] == RUNTIME]
        if commands:
            pending[k] = commands
        else:
            del pending[k]
    between = set()
    if getattr(self.team, "cfg", {}).get("deliver_between_turns", True):
        for k in sessions:
            rec = st.get(k, {})
            if status.get(k) == "working" and k not in held and k not in refreshing \
                    and (pending.get(k) or rec.get("awaiting_turn")):
                if self.between_turns(k, rec, now):
                    between.add(k)
    # A ready session still awaiting its turn may have run a slash command, which starts none: its transcript
    # says so before plan puts the prompt back. Not gated by deliver_between_turns, which is
    # about prompting working sessions; this only confirms a delivery already made.
    for k in sessions:
        rec = st.get(k, {})
        if status.get(k) in READY and rec.get("awaiting_turn"):
            self.prompt_ran(rec)
    acts = plan([(k, s.kind) for k, s in sessions.items()], status, pending, st, now,
                self.team.cap, self.team.swap_idle_min, self.team.blocked_alert_min,
                gather_s=getattr(self.team, "gather_s", GATHER_S), warm_s=getattr(self.team, "warm_s", WARM_S),
                held=held, idle_exit_min=getattr(self.team, "idle_exit_min", 0),
                keep_awake=getattr(self.team, "keep_awake", lambda: set())(), between_turns=between)
    # A session marked by `restart-when-safe` is ended once it is safe to (keep_awake does not exempt it); its
    # next start writes a fresh launch script. Only pending's queued mail keeps it: held mail and mail behind a
    # no-turn episode stay in the store across the restart, and nothing releases them while it stays idle.
    acts += restart_marked(list(sessions), status, pending, st, now, held=held, acts=acts)
    if self.files.exists(self.team.dir / "down") or getattr(self.team, "halted", lambda: False)():
        # `codeteam2 down` is ending the team (the loop prompted a lane in the same second down sent it
        # /exit: plugin smoke run, 2026-10-25), or the user halted it (team/HALTED): start, prompt and stop
        # nothing. Claude's exit question is still answered (confirm_exit; the screen pass above answers it
        # too) and alerts still go. Mail is still taken in and patrol still records; no mail reaches a session.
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
                # "sleep" leaves a session whose background work runs; the mark stays until /exit is sent.
                if self.stop(s, st, "sleep"):
                    st[s.key].pop("restart_pending", None)
                    self.log(f"{s.display}: ended for its restart")
            elif a[0] == "alert":
                self.alert(s, a[2], st)
            elif a[0] == "starve":
                self.starve(s, a[2], a[3], st)
            elif a[0] == "confirm_exit":
                self.confirm_exit(s, st)
            elif a[0] == "redeliver":
                self.redeliver(s, a[2], st)
        except HerdrError as e:
            self.log(f"{a[0]} {s.display}: {e}")
    self.waited = waited
    if waited:
        self.log(f"{waited} action(s) wait for a fresh observation: this loop acted after its last observation")
    if not (self.files.exists(self.team.dir / "down") or getattr(self.team, "halted", lambda: False)()):
        # idle_mode "clear": an idle session goes to a handoff and is cleared instead of compacted (idle_clear).
        idle = "idle_clear" if getattr(self.team, "idle_mode", "compact") == "clear" else "refresh_idle"
        try:
            getattr(self, idle)(status, pending, st, now, held, sessions)
        except Exception as e:          # a refresh or a clear is an economy: it never stops the loop
            self.log(f"{idle}: {type(e).__name__}: {e}")
        actions = AgentCheck(self.team, self.store, self.herdr, self.transcript, self.stop, self.log, self._waits)
        check_agents(self.files, self.ports.resume_turn(), actions, sessions, status, st, now, held)
    self.patrol(status, st, now)
    self.disk_watch(st, now)
    self.backup(st, now)
    self.docs(status, st, now)
    self.docs_review(status, st, now)
    self.show_in_herdr(obs, waiting_n, st)
    self.team.save_state(st, base)
    return acts, status
