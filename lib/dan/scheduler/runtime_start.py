"""Runtime.start: a session started in its pane, its first prompt carrying its mail."""
from dan.model.errors import HerdrError, ManifestError
from dan.model.harness import Harness
from dan.model.mail import FLAG_NO_WAKE, RUNTIME
from dan.model.scheduler import START_GRACE_S
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED
from dan.team.team_seat_recovery import seat_recovery
from dan.transcripts.earlier_sids import earlier_sids

from .agy_launch import agy_launch
from .codex_launch import codex_launch
from .codex_seat import codex_seat
from .constants import BUNDLE_MAX
from .grok_launch import grok_launch
from .native_stopped import native_stopped
from .refuse_codex_launch import refuse_codex_launch
from .refuse_unknown_harness import refuse_unknown_harness
from .verify_codex_launch import verify_codex_launch

_NATIVE = {Harness.AGY: agy_launch, Harness.GROK: grok_launch}


def _first_mail(self, key, seat, refreshing):
    if seat or refreshing or codex_seat(self, key) or not getattr(self.team, "mail_in_first_prompt", True):
        return []
    return [m for m in self.store.pending(key)
            if m["kind"] != RUNTIME and not m["flags"] & FLAG_NO_WAKE][:BUNDLE_MAX]


def _native(self, s, rec, harness):
    """The native CLI's command builder, or None when the seat must not start."""
    def pilot_binary(harness, record_path, **_):
        return self.team.native_pilot_binary(harness, record_path)

    try:
        return _NATIVE[harness](self, s, pilot_binary, self.team.native_launch_argv)
    except ValueError as exc:
        return refuse_codex_launch(self, s, rec, str(exc), f"{harness} launch")


def _prepare(self, s, rec):
    """(harness, launch), made before the seat has a pane, or None to refuse the start. launch is Codex's
    write_launch_script arguments, a native CLI's command builder, or empty for Claude Code."""
    try:
        harness = self.seat_harness(self.team.data.manifest, s.key)
    except ManifestError as exc:
        return refuse_unknown_harness(self, s, rec, str(exc))
    if harness not in tuple(Harness):
        return refuse_unknown_harness(self, s, rec, f"harness {harness!r}")
    if harness == Harness.CLAUDE_CODE:
        return harness, {}
    launch = codex_launch(self, s, rec) if harness == Harness.CODEX else _native(self, s, rec, harness)
    return None if launch is None else (harness, launch)


def _script(self, s, harness, launch, resume_sid, seat, mail):
    """Write the seat's launch script; return it, the sid to record (None when a native CLI chooses its own) and a
    native seat's owed model check."""
    text = self.message_text(s, mail) if mail else None
    if harness not in _NATIVE:
        first = {"first_prompt": f"/seat-resume {seat}"} if seat else {}
        return *self.team.write_launch_script(s, resume_sid=resume_sid, mail=text, **first, **launch), None
    parts = [f"You are {s.display}, part of team {self.team.product}. Messages from the team arrive as prompts that "
             "begin with [codeteam]."]
    if not resume_sid:
        target = self.team.ports.seats.launch_target(self.team.team_json(), s.key)
        parts.append(seat_recovery(self.files, self.team.product, self.team.manifest, s.display, target.session_dir))
    if seat:
        parts.append(f"Resume your seat: /seat-resume {seat}")
    if text:
        parts.append(f"Mail waiting for you:\n{text}")
    argv, sid, check = launch(resume_sid, "\n\n".join(parts))
    return self.team.write_launch_script(s, exec_argv=argv, thread_id=sid)[0], sid, check


def start(self, s: Session, st, resume=False) -> bool:
    if self.files.exists(self.team.dir / "down"):
        self.log(f"{s.display}: not started; team is down")
        return False
    if getattr(self.team, "halted", lambda: False)():
        self.log(f"{s.display}: not started; team is halted")
        return False
    if native_stopped(self, s, st.get(s.key, {})):
        self.log(f"{s.display}: not started; its model check stopped this assignment")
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
        prepared = _prepare(self, s, st.setdefault(s.key, {}))
        if prepared is None:
            return False
        harness, launch = prepared
        workspace = self.workspace()
        try:
            pane = self.ensure_pane(s, workspace)
        except HerdrError:
            failed = {"starting_at": self.clock.now(), "startup_mids": [], "first_turn_seen": False}
            fresh.setdefault(s.key, {}).update(failed)
            self.team._write_state(fresh)
            st.setdefault(s.key, {}).update(failed)
            raise
        if harness == Harness.CODEX and not verify_codex_launch(self, s, st, launch):
            return False
        _launch(self, s, st, fresh, pane, resume, harness, launch)
        return True


def _launch(self, s, st, fresh, pane, resume, harness, launch):
    seat = st.get(s.key, {}).get("seat_resume")
    mail = _first_mail(self, s.key, seat, fresh.get(s.key, {}).get("refresh_mids"))
    starting_at = self.clock.now()
    fresh.setdefault(s.key, {}).update({"starting_at": starting_at, "startup_mids": [m["id"] for m in mail],
                                        "first_turn_seen": False, "unrecorded_before_change": None})
    self.team._write_state(fresh)
    mail = [m for m in mail if self.store.mark(m["id"], "delivered", "in the first prompt", only_from="queued")]
    old = st.get(s.key, {})
    resume_sid = old.get("sid") if resume and not seat and old.get("sid_harness", harness) == harness else None
    script, sid, check = _script(self, s, harness, launch, resume_sid, seat, mail)
    if seat and harness == Harness.CODEX:
        self.store.add("runtime", NEW_STORED.sender, RUNTIME, s.display, s.key, f"/seat-resume {seat}")
    rec = {"sid": sid, "sid_harness": harness, "codex_launch_refused": None, "native_model": check,
           "earlier_sids": earlier_sids(st.get(s.key, {}), sid, starting_at, fresh.get(s.key, {})),
           "starting_at": starting_at, "awaiting_turn": False, "alerted": False,
           "starve_alerted": False, "wake_requested": None, "first_turn_seen": False, "last_mid": None,
           "last_mids": [], "stopping_at": None, "stop_reason": None,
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
