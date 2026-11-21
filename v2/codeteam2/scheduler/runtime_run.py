"""Runtime.run: the loop, one tick per poll, under the team's run lock."""
import fcntl
import time
import traceback

# ts is read on the package at call time, so one patch of codeteam2.scheduler.ts sets the clock for
# every caller and for up_start (test_v2.py, integration/test_loop.py, test_cmd_up_stagger.py).
from .. import scheduler as _pkg


REACT_S = 1.0                # cap the pause after a deferred planned action to re-observe sooner without spinning
REACT_MAX = 10               # a failing acting call also stamps Herdr.last_action: repeated deferral could
                             # otherwise re-tick indefinitely; after this many quick pauses, sleep poll_s once


def loop_alive(self):
    """True when a loop holds this team's lock (the heartbeat alone misleads right after a restart)."""
    try:
        with open(self.team.dir / "run.lock", "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            fcntl.flock(f, fcntl.LOCK_UN)
            return False
    except BlockingIOError:
        return True


def run(self, once=False):
    lock = open(self.team.dir / "run.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("codeteam2 run: another loop is already running for this team")
    self.herdr.ensure_server(str(self.team.dir / "herdr-server.log"))
    last = None
    seen_mtime = self.manifest_mtime()
    quick = 0
    while True:
        try:
            self.waited = 0
            # The manifest changed (an agent, a model, a window): read it again and re-render the role
            # files, so the next session started gets it. The loop read it once before (2026-10-27:
            # moot's new agents sat unused in a loop started three hours earlier).
            m = self.manifest_mtime()
            if m != seen_mtime:
                seen_mtime = m
                self.reload()
            acts, status = self.tick()
            line = " ".join(f"{k}={v}" for k, v in sorted(status.items()))
            # Logged when it changes: a delivery held tick after tick (someone typing, or a subagent's view shown) is said once.
            if (line, repr(acts)) != last:
                self.log(f"state: {line}" + (f" | actions: {acts}" if acts else ""))
                last = (line, repr(acts))
            # Replace after writing so readers don't see truncation; the new mtime lets the watchdog track freshness.
            tmp = self.team.dir / "heartbeat.tmp"
            tmp.write_text(str(int(_pkg.ts())))
            tmp.replace(self.team.dir / "heartbeat")
        except Exception as e:      # the loop keeps going; the error is logged
            self.log(f"tick error: {type(e).__name__}: {e}\n{traceback.format_exc(limit=3)}")
        if once:
            return
        if self.waited > 0 and quick < REACT_MAX:
            quick += 1
            time.sleep(min(REACT_S, self.team.poll_s))
        else:
            quick = 0
            time.sleep(self.team.poll_s)
