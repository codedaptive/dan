"""Runtime.start: a session started in its pane, its first prompt carrying its mail."""
# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..helpers.earlier_sids import earlier_sids
from ..herdr import HerdrError
from ..store import RUNTIME
from ..team import Session
from .constants import BUNDLE_MAX, START_GRACE_S


def start(self, s: Session, st, resume=False) -> bool:
    self.ensure_lane_rendered(s)
    # Refresh trust at each start: running sessions can rewrite ~/.claude.json and drop another
    # process's entry, leaving a new session at the trust dialog.
    approve = getattr(self.team, "approve_dirs", None)
    if approve:
        try:
            approve()
        except (OSError, ValueError) as e:
            self.log(f"trust: {e}")
    with self.team.state_lock():
        fresh = self.team._read_state()
        prev = fresh.get(s.key, {}).get("starting_at") or 0
        if _pkg.ts() - prev < START_GRACE_S:
            self.log(f"{s.display}: started {int(_pkg.ts()-prev)}s ago; not started again")
            return False
        # Pane setup can take several herdr calls; an interruption there must not leave a start record.
        ws = self.workspace()
        pane = self.ensure_pane(s, ws)
        # Record candidates before claiming them so a later tick can recover mail marked delivered
        # if the start is killed. Only claimed non-runtime mail goes in the first prompt, saving a turn.
        # A staff start killed after this record but before pane_run stays down through the grace period;
        # after that, mail, a wake still pending or an up can bring it back.
        # A lane ended by clear mode starts fresh on its handoff: "/seat-resume <key>" is its whole first prompt,
        # and its mail waits in the queue for delivery after that turn.
        seat = st.get(s.key, {}).get("seat_resume")
        mail = []
        if getattr(self.team, "mail_in_first_prompt", True) and not seat:
            mail = [m for m in self.store.pending(s.key) if m["kind"] != RUNTIME][:BUNDLE_MAX]
        starting_at = _pkg.ts()
        # The claim resets first_turn_seen so a start killed before rec lands cannot pair this starting_at with
        # the old flag, which would show a first turn that never ran; sid stays, so until rec replaces it a retry
        # can resume the old conversation when its transcript is under the launch cwd. It clears
        # unrecorded_before_change too: a process this start puts in the pane is owed its own identity, and mail
        # after its first prompt is typed into it only once that identity is recorded (SPEC-gortex-additions-2026-11-28,
        # section 3, point 7).
        fresh.setdefault(s.key, {}).update({"starting_at": starting_at, "startup_mids": [m["id"] for m in mail],
                                            "first_turn_seen": False, "unrecorded_before_change": None})
        self.team._write_state(fresh)
        mail = [m for m in mail if self.store.mark(m["id"], "delivered", "in the first prompt", only_from="queued")]
        # first_prompt goes only when set, so a Team stand-in whose write_launch_script takes none still starts.
        first = {"first_prompt": f"/seat-resume {seat}"} if seat else {}
        resume_sid = st.get(s.key, {}).get("sid") if resume and not seat else None
        script, sid = self.team.write_launch_script(
            s, resume_sid=resume_sid, mail=self.message_text(s, mail) if mail else None, **first)
        # A different new sid moves the replaced sids to earlier_sids: the caller's earlier_sids (follow_clear moves
        # the tick's st sid, with its end time, before the tick saves it) are merged with the record on disk's by end
        # time, then the disk's sid and the caller's sid, when not yet listed, are added ended at starting_at.
        rec = {"sid": sid, "earlier_sids": earlier_sids(st.get(s.key, {}), sid, starting_at, fresh.get(s.key, {})),
               "starting_at": starting_at, "awaiting_turn": False, "alerted": False,
               "starve_alerted": False, "wake_requested": None, "first_turn_seen": False, "last_mid": None,
               "last_mids": [],
               # A stop from before this start that no tick saw end must not answer a later exit dialog.
               "stopping_at": None, "stop_reason": None,
               # The new start owns the lane's folder: an idle exit before it no longer asks for a clean.
               "clean_on_exit": None,
               # A start writes a fresh launch script, which is what a restart mark asks for.
               "restart_pending": None,
               # The handoff a clear-mode exit left is resumed by this start's first prompt, once.
               "seat_resume": None,
               # A clear in progress belonged to the run that has ended.
               "idle_clear": None,
               # This start owns no earlier process: the tick records the one it puts in the pane
               # (capture_identity), and until then a stop, and mail or a key typed into the pane, is refused
               # (identity_refused, typing_refused); the mail exception for a session from before identities
               # were recorded ends here, and so does any unknown-owner episode and its stop backoff.
               "identity": None, "identity_owed": True, "unknown_owner": None, "unrecorded_before_change": None,
               "unknown_owner_since": None, "stop_retry_at": None, "stop_refusals": 0,
               "startup_mids": [m["id"] for m in mail],
               # Completed turns are counted per terminal; a larger count proves the first turn ran.
               "start_completion": st.get(s.key, {}).get("completion_seq") or 0,
               "start_term": st.get(s.key, {}).get("completion_term")}
        fresh[s.key].update(rec)
        self.team._write_state(fresh)
        pane = self.panes_by_label(ws).get(s.agent, {}).get("pane_id")
        if not pane:
            raise HerdrError("pane", f"no pane labelled {s.agent} after setup")
        self.herdr.pane_run(pane, f"bash {script}")
        st.setdefault(s.key, {}).update(rec)
        # A resume falls back to a fresh sid when no transcript is under the launch cwd; only a kept sid resumed.
        self.log(f"start {s.display} in {pane}{' (resume)' if resume_sid and sid == resume_sid else ''}"
                 + (f" with {', '.join('#%d' % m['id'] for m in mail)} in its first prompt" if mail else ""))
        return True
