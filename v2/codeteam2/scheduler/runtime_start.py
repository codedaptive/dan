"""Runtime.start: a session started in its pane, its first prompt carrying its mail."""
import os

# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (test_v2.py, integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg
from ..herdr import HerdrError
from ..store import RUNTIME
from ..team import Session
from .constants import BUNDLE_MAX, START_GRACE_S


def ensure_lane_rendered(self, s: Session) -> None:
    """A lane folder made when its first message arrives has no .claude until the roles are rendered, and a
    session started there exits at once (codeteam-jj #3802/#3803, 2026-11-11). Render the roles first. A
    render error is logged and never stops the start."""
    lane_dir = getattr(self.team.t, "lane_dir", None)
    render = getattr(self.team, "render_roles", None)
    if s.kind != "lane" or lane_dir is None or render is None:
        return
    try:
        if not os.path.isdir(os.path.join(str(lane_dir(s.key)), ".claude")):
            render()
            self.log(f"{s.display}: its folder had no .claude; roles rendered before the start")
    except Exception as e:      # a render must never stop a start
        self.log(f"render roles for {s.display}: {type(e).__name__}: {e}")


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
        mail = []
        if getattr(self.team, "mail_in_first_prompt", True):
            mail = [m for m in self.store.pending(s.key) if m["kind"] != RUNTIME][:BUNDLE_MAX]
        starting_at = _pkg.ts()
        fresh.setdefault(s.key, {}).update({"starting_at": starting_at, "startup_mids": [m["id"] for m in mail]})
        self.team._write_state(fresh)
        mail = [m for m in mail if self.store.mark(m["id"], "delivered", "in the first prompt", only_from="queued")]
        script, sid = self.team.write_launch_script(
            s, resume_sid=st.get(s.key, {}).get("sid") if resume else None,
            mail=self.message_text(s, mail) if mail else None)
        rec = {"sid": sid, "starting_at": starting_at, "awaiting_turn": False, "alerted": False,
               "starve_alerted": False, "wake_requested": None, "first_turn_seen": False, "last_mid": None,
               "last_mids": [],
               # A stop from before this start that no tick saw end must not answer a later exit dialog.
               "stopping_at": None, "stop_reason": None,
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
        self.log(f"start {s.display} in {pane}{' (resume)' if resume else ''}"
                 + (f" with {', '.join('#%d' % m['id'] for m in mail)} in its first prompt" if mail else ""))
        return True
