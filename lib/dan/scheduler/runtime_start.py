"""Runtime.start: a session started in its pane, its first prompt carrying its mail."""
from dan.model.errors import HerdrError
from dan.model.mail import FLAG_NO_WAKE, RUNTIME
from dan.model.scheduler import START_GRACE_S
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED
from dan.transcripts.earlier_sids import earlier_sids

from .codex_launch import codex_launch
from .codex_seat import codex_seat
from .constants import BUNDLE_MAX
from .verify_codex_launch import verify_codex_launch


def _first_mail(self, key, seat, refreshing):
    if seat or refreshing or codex_seat(self, key) or not getattr(self.team, "mail_in_first_prompt", True):
        return []
    return [m for m in self.store.pending(key)
            if m["kind"] != RUNTIME and not m["flags"] & FLAG_NO_WAKE][:BUNDLE_MAX]


def start(self, s: Session, st, resume=False) -> bool:
    if self.files.exists(self.team.dir / "down"):
        self.log(f"{s.display}: not started; team is down")
        return False
    if getattr(self.team, "halted", lambda: False)():
        self.log(f"{s.display}: not started; team is halted")
        return False
    self.ensure_lane_rendered(s)
    approve = getattr(self.team, "approve_dirs", None)
    if approve:
        approve(warn=self.log)
    with self.team.state_lock():
        fresh = self.team._read_state()
        prev = fresh.get(s.key, {}).get("starting_at") or 0
        if self.clock.now() - prev < START_GRACE_S:
            self.log(f"{s.display}: started {int(self.clock.now()-prev)}s ago; not started again")
            return False
        codex = {}
        if codex_seat(self, s.key):
            codex = codex_launch(self, s, st.setdefault(s.key, {}))
            if codex is None:
                return False
        workspace = self.workspace()
        try:
            pane = self.ensure_pane(s, workspace)
        except HerdrError:
            failed = {"starting_at": self.clock.now(), "startup_mids": [], "first_turn_seen": False}
            fresh.setdefault(s.key, {}).update(failed)
            self.team._write_state(fresh)
            st.setdefault(s.key, {}).update(failed)
            raise
        if not verify_codex_launch(self, s, st, codex):
            return False
        _launch(self, s, st, fresh, pane, resume, codex)
        return True


def _launch(self, s, st, fresh, pane, resume, codex):
    seat = st.get(s.key, {}).get("seat_resume")
    mail = _first_mail(self, s.key, seat, fresh.get(s.key, {}).get("refresh_mids"))
    starting_at = self.clock.now()
    fresh.setdefault(s.key, {}).update({"starting_at": starting_at, "startup_mids": [m["id"] for m in mail],
                                        "first_turn_seen": False, "unrecorded_before_change": None})
    self.team._write_state(fresh)
    mail = [m for m in mail if self.store.mark(m["id"], "delivered", "in the first prompt", only_from="queued")]
    first = {"first_prompt": f"/seat-resume {seat}"} if seat else {}
    resume_sid = st.get(s.key, {}).get("sid") if resume and not seat else None
    script, sid = self.team.write_launch_script(
        s, resume_sid=resume_sid, mail=self.message_text(s, mail) if mail else None, **first, **codex)
    if seat and codex:
        self.store.add("runtime", NEW_STORED.sender, RUNTIME, s.display, s.key, f"/seat-resume {seat}")
    rec = {"sid": sid, "earlier_sids": earlier_sids(st.get(s.key, {}), sid, starting_at, fresh.get(s.key, {})),
           "starting_at": starting_at, "awaiting_turn": False, "alerted": False,
           "starve_alerted": False, "wake_requested": None, "first_turn_seen": False, "last_mid": None,
           "last_mids": [],
           "stopping_at": None, "stop_reason": None,
           "clean_on_exit": None,
           "restart_pending": None, "restart_marked_at": None, "restart_unreadable_reported": None,
           "stop_screen_hold": None,
           "seat_resume": None,
           "first_mail_typed": None,
           "idle_clear": None,
           "identity": None, "identity_owed": True, "unknown_owner": None, "unrecorded_before_change": None,
           "unknown_owner_since": None, "stop_retry_at": None, "stop_refusals": 0,
           "startup_mids": [m["id"] for m in mail],
           "start_completion": st.get(s.key, {}).get("completion_seq") or 0,
           "start_term": st.get(s.key, {}).get("completion_term")}
    fresh[s.key].update(rec)
    self.team._write_state(fresh)
    self.herdr.pane_run(pane, f"bash {script}")
    st.setdefault(s.key, {}).update(rec)
    self.log(f"start {s.display} in {pane}{' (resume)' if resume_sid and sid == resume_sid else ''}"
             + (f" with {', '.join('#%d' % m['id'] for m in mail)} in its first prompt" if mail else ""))
