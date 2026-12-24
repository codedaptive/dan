"""Runtime.start: a session started in its pane, its first prompt carrying its mail."""
from dan.model.errors import HerdrError
from dan.model.mail import RUNTIME
from dan.model.scheduler import START_GRACE_S
from dan.model.team import Session
from dan.transcripts.earlier_sids import earlier_sids

from .constants import BUNDLE_MAX
from .runtime_refuse_launch import refuse_launch


def _can_start(rt, s, st, fresh, resume_sid):
    prev = fresh.get(s.key, {}).get("starting_at") or 0
    elapsed = rt.clock.now() - prev
    if elapsed < START_GRACE_S:
        rt.log(f"{s.display}: started {int(elapsed)}s ago; not started again")
        return False
    fn = getattr(rt.team, "launch_refusal", None)
    if fn and (reason := fn(s, resume_sid=resume_sid)):
        refuse_launch(rt, s, st, fresh, reason)
        return False
    return True


def _claim_start(rt, key, fresh, seat):
    record = fresh.setdefault(key, {})
    mail = []
    if getattr(rt.team, "mail_in_first_prompt", True) and not seat and not record.get("refresh_mids"):
        mail = [m for m in rt.store.pending(key) if m["kind"] != RUNTIME][:BUNDLE_MAX]
    starting_at = rt.clock.now()
    claim = record | {"starting_at": starting_at, "startup_mids": [m["id"] for m in mail],
                      "first_turn_seen": False, "unrecorded_before_change": None}
    rt.team._write_state(fresh | {key: claim})
    return starting_at, [m for m in mail
                         if rt.store.mark(m["id"], "delivered", "in the first prompt", only_from="queued")]


def _log_start(rt, s, pane, resumed, mail):
    text = f"start {s.display} in {pane}"
    if resumed:
        text += " (resume)"
    if mail:
        text += f" with {', '.join('#%d' % m['id'] for m in mail)} in its first prompt"
    rt.log(text)


def start(self, s: Session, st, resume=False) -> bool:
    self.ensure_lane_rendered(s)
    approve = getattr(self.team, "approve_dirs", None)
    if approve:
        approve(warn=self.log)
    with self.team.state_lock():
        fresh = self.team._read_state()
        seat = st.get(s.key, {}).get("seat_resume")
        resume_sid = st.get(s.key, {}).get("sid") if resume and not seat else None
        if not _can_start(self, s, st, fresh, resume_sid):
            return False
        ws = self.workspace()
        self.ensure_pane(s, ws)
        starting_at, mail = _claim_start(self, s.key, fresh, seat)
        first = {"first_prompt": f"/seat-resume {seat}"} if seat else {}
        script, sid = self.team.write_launch_script(
            s, resume_sid=resume_sid, mail=self.message_text(s, mail) if mail else None, **first)
        rec = {"sid": sid, "earlier_sids": earlier_sids(st.get(s.key, {}), sid, starting_at, fresh[s.key]),
               "starting_at": starting_at, "awaiting_turn": False, "alerted": False, "launch_refused": None,
               "starve_alerted": False, "wake_requested": None, "first_turn_seen": False, "last_mid": None,
               "last_mids": [],
               "stopping_at": None, "stop_reason": None,
               "clean_on_exit": None,
               "restart_pending": None,
               "seat_resume": None,
               "idle_clear": None,
               "identity": None, "identity_owed": True, "unknown_owner": None, "unrecorded_before_change": None,
               "unknown_owner_since": None, "stop_retry_at": None, "stop_refusals": 0,
               "startup_mids": [m["id"] for m in mail],
               "start_completion": st.get(s.key, {}).get("completion_seq") or 0,
               "start_term": st.get(s.key, {}).get("completion_term")}
        fresh[s.key].update(rec)
        self.team._write_state(fresh)
        pane = self.panes_by_label(ws).get(s.agent, {}).get("pane_id")
        if not pane:
            raise HerdrError("pane", f"no pane labelled {s.agent} after setup")
        self.herdr.pane_run(pane, f"bash {script}")
        st.setdefault(s.key, {}).update(rec)
        _log_start(self, s, pane, resume_sid and sid == resume_sid, mail)
        return True
