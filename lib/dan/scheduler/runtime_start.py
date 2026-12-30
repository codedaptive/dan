from pathlib import Path
from uuid import uuid4

from dan.manifest.tab_of import tab_of
from dan.model.errors import TerminalError
from dan.model.is_director import is_director
from dan.model.mail import RUNTIME
from dan.model.scheduler import START_GRACE_S
from dan.model.team import Session
from dan.seat.approve_director_includes import approve_director_includes
from dan.seat.start_seat import start_seat
from dan.team.team_launch_history import LaunchHistory
from dan.transcripts.earlier_sids import earlier_sids

from .constants import BUNDLE_MAX
from .end_run import end_run
from .record_delivery import record_delivery
from .recorded_address import recorded_address
from .record_start import record_start
from .runtime_refuse_launch import refuse_launch
from .take_end import take_end
from .timed_wake_sent import timed_wake_sent


def _last_run_over(rt, s, rec, tick_rec):
    address = recorded_address(rec)
    if address is None:
        return True
    same_run = tick_rec.get("address") == address
    if same_run and tick_rec.get("ended_at") is not None:
        take_end(rec, tick_rec)
        return True
    try:
        live = rt.terminals.get(address).state == "live"
    except TerminalError as e:
        if e.kind != "not_found":
            rt.log(f"start {s.display} not made: its run at {address} cannot be read: {e}")
            return False
        live = False
    if live:
        rt.log(f"start {s.display} not made: its run at {address} is live")
        return False
    end_run(rt, s, rec, rt.clock.now(), None, "lost")
    if same_run:
        take_end(tick_rec, rec)
    return True


def _can_start(rt, s, st, fresh, resume_sid, run_ended):
    prev = fresh.get(s.key, {}).get("starting_at") or 0
    elapsed = rt.clock.now() - prev
    if elapsed < START_GRACE_S:
        rt.log(f"{s.display}: started {int(elapsed)}s ago; not started again")
        if run_ended:
            rt.team._write_state(fresh)
        return False
    if reason := rt.team.launch_refusal(s, resume_sid=resume_sid):
        refuse_launch(rt, s, st, fresh, reason)
        return False
    return True


def _forget_recovery_failure(rec, start_id):
    if start_id:
        rec.pop("recovery_failed", None)


def _claim_start(rt, key, fresh, no_mail, harness="claude", standing=False):
    record = fresh.setdefault(key, {})
    mail = []
    if (harness != "codex" and getattr(rt.team, "mail_in_first_prompt", True) and not no_mail
            and not record.get("refresh_mids")):
        mail = [m for m in rt.store.pending(key) if m["kind"] != RUNTIME][:BUNDLE_MAX]
    starting_at = rt.clock.now()
    start_id, delivery_id = (str(uuid4()), str(uuid4())) if standing else (None, None)
    _forget_recovery_failure(record, start_id)
    claim = record | {"starting_at": starting_at, "start_id": start_id, "delivery_id": delivery_id,
                      "startup_mids": [m["id"] for m in mail], "first_turn_seen": False, "recovery_pending": standing}
    rt.team._write_state(fresh | {key: claim})
    return starting_at, start_id, delivery_id, [
        m for m in mail if rt.store.mark(m["id"], "delivered", "in the first prompt", only_from="queued")]


def _run(rt, s, script):
    data = rt.team.data
    tab = tab_of(s, data.manifest)
    try:
        return start_seat(rt.terminals, s.agent, str(s.cwd), str(script), rt.team.product, s.kind, tab)
    except TerminalError as e:
        rt.log(f"start {s.display}: {e}")
        return None


def _log_start(rt, s, address, resumed, mail):
    text = f"start {s.display} in {address}"
    if resumed:
        text += " (resume)"
    if mail:
        text += f" with {', '.join('#%d' % m['id'] for m in mail)} in its first prompt"
    rt.log(text)


def _check_director_includes(rt, s) -> bool:
    data = rt.team.data
    row = data.assistants.get(s.key, {})
    if not is_director(row):
        return True
    try:
        _, _, lines = approve_director_includes(
            rt.files, rt.clock, data.root, {s.key: row}, lambda _name: s.cwd, rt.team.settings.claude_json)
    except (OSError, ValueError, TypeError, AttributeError) as e:
        rt.log(f"start {s.display} not made: its CLAUDE.md includes check failed: {e}")
        return False
    for line in lines:
        rt.log(line)
    return True


def start(self, s: Session, st, resume=False, reason="mail") -> bool:
    if self.terminals is None:
        self.log(f"start {s.display} not made: no terminals (the team's hc session has no socket)")
        return False
    self.ensure_lane_rendered(s)
    approve = getattr(self.team, "approve_dirs", None)
    if approve:
        approve(warn=self.log)
    if not _check_director_includes(self, s):
        return False
    with self.team.state_lock():
        fresh = self.team._read_state()
        disk_rec = fresh.get(s.key, {})
        had_run = recorded_address(disk_rec) is not None
        if not _last_run_over(self, s, disk_rec, st.get(s.key, {})):
            return False
        seat = st.get(s.key, {}).get("seat_resume")
        resume_sid = st.get(s.key, {}).get("sid") if resume and not seat else None
        if not _can_start(self, s, st, fresh, resume_sid, had_run):
            return False
        standing = s.kind in ("staff", "lane")
        LaunchHistory.supersede(self.files, self.log, s.key, fresh.get(s.key, {}))
        starting_at, start_id, delivery_id, mail = _claim_start(
            self, s.key, fresh, seat or standing, s.harness, standing)
        first = {"first_prompt": f"/seat-resume {seat}"} if seat else {}
        binding = {}
        script, sid = self.team.write_launch_script(
            s, resume_sid=resume_sid, mail=self.message_text(s, mail) if mail else None, start_id=start_id,
            binding=binding, delivery_id=delivery_id, **first)
        session_dir = str(self.team.ports.seats.launch_target(self.team.team_json(), s.key).session_dir)
        rec = {"sid": sid, "start_id": start_id, "delivery_id": delivery_id,
               "earlier_sids": earlier_sids(st.get(s.key, {}), sid, starting_at, fresh[s.key]),
               "starting_at": starting_at, "awaiting_turn": False, "alerted": False, "launch_refused": None,
               "starve_alerted": False, "wake_requested": None, "first_turn_seen": False, "last_mid": None,
               "last_mids": [],
               "stopping_at": None, "stop_reason": None,
               "clean_on_exit": None,
               "restart_pending": None, "restart_marked_at": None,
               "seat_resume": None, "recovery_pending": standing,
               "idle_clear": None,
               "identity": None, "unknown_owner": None, "unknown_owner_since": None,
               "harness": s.harness,
               "session_dir": session_dir,
               "launch_draft": LaunchHistory.draft(session_dir, Path(self.team.manifest).stem, s.key, start_id,
                                                   starting_at, binding),
               "launch_backlog": fresh[s.key].get("launch_backlog", []),
               "startup_mids": [m["id"] for m in mail]}
        record = fresh[s.key]
        rec.update(timed_wake_sent(record, rec["startup_mids"], starting_at))
        record.update(rec)
        self.team._write_state(fresh)
        address = _run(self, s, script)
        if address is None:
            return False
        record_start(rec, address, starting_at, record.pop("start_reason", None) or reason, record.get("address"))
        record_delivery(rec, rec["startup_mids"], address)
        LaunchHistory.settle(self.files, self.log, s.key, rec)
        record.update(rec)
        self.team._write_state(fresh)
        st.setdefault(s.key, {}).update(rec)
        st[s.key].pop("start_reason", None)
        _forget_recovery_failure(st[s.key], start_id)
        _log_start(self, s, address, resume_sid and sid == resume_sid, mail)
    self.name_tabs([tab_of(s, self.team.data.manifest)])
    return True
