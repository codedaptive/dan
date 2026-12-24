from __future__ import annotations

import contextlib
import datetime as dt
import json
import sys
from pathlib import Path

from dan.paths.env_name import env_name

from .resources import Resources

COMPACT_MARKERS = ('"compact_boundary"', '"isCompactSummary":true', '"isCompactSummary": true')


class RtRegistry(Resources):
    COMPACT_MARKERS = COMPACT_MARKERS

    def cmd_register(self, args):
        """Record the session's pid with its start time. A failed start-time probe logs "owner probe failed",
        writes nothing and returns 1."""
        try:
            birth = self.proc_start(args.pid)
        except RuntimeError as ex:
            self.log(f"{args.name}: owner probe failed: {ex}")
            return 1
        with self.registry(args) as reg:
            e = reg["sessions"].setdefault(args.name, {})
            e.update(
                state="awake",
                pid=args.pid,
                birth=birth,
                cwd=self.ports.files.realpath(args.cwd),
                mail=self.ports.files.realpath(args.mail),
                target=args.target,
                launch=args.launch,
                launched_at=self.now(),
                pending_exit=None,
                compact_try=None,
                compact_fail=e.get("compact_fail", 0),
            )
            for k in ("swt", "transcript", "match"):
                v = getattr(args, k)
                if v:
                    e[k] = self.ports.files.realpath(v) if k != "match" else v
        for d in self.mail_dirs(args.mail):
            self.ports.files.ensure_folder(d)
        self.log(f"{args.name}: registered pid {args.pid}")
        return 0

    def cmd_status(self, args):
        with self.registry(args) as reg:
            for name, e in sorted(reg["sessions"].items()):
                idle = (self.now() - self.last_activity(e)) / self.HOUR if e.get("mail") else 0
                extra = " pending-exit" if e.get("pending_exit") else ""
                print(
                    f"{name:24} {e.get('state', '?'):7} pid={e.get('pid')} idle={idle:.1f}h "
                    f"compact_fail={e.get('compact_fail', 0)}{extra}",
                    file=self.ports.stdout(),
                )
        return 0

    def cmd_tick(self, args):
        """Check awake sessions: record compact attempts or request an idle reply before a precise kill.

        The default exit threshold is 1 hour; compaction at 3 hours is reached only when
        CT_EXIT_HOURS is set above CT_COMPACT_HOURS, since exit is checked first. The tick
        types nothing into a session: past the exit threshold it waits for the process to end
        and otherwise mails an idle check; past the compact threshold it records the attempt
        and confirms it from the transcript's compaction count. Clean a session's worktree
        when it is put to sleep, not on subsequent ticks while it is asleep.
        """
        with self.registry(args) as reg:
            for name, e in sorted(reg["sessions"].items()):
                if e.get("state") != "awake":
                    continue
                if not self.alive(e.get("pid")):
                    self.put_to_sleep(name, e, "process ended")
                    continue
                idle = self.now() - self.last_activity(e)
                pend = e.get("pending_exit")
                if pend:
                    reply = self.mail_dirs(e["mail"])[1] / pend
                    answer = self.ports.files.read_text(reply).strip().lower() if self.ports.files.exists(reply) else ""
                    if answer.startswith("busy"):
                        e.update(pending_exit=None, activity_floor=self.now())
                        self.log(f"{name}: answered busy; idle reset")
                    elif self.precise_kill(name, e):
                        self.put_to_sleep(name, e, f"kill after idle check ({answer or 'no answer'})")
                    continue
                if idle >= self.EXIT_AFTER:
                    if self.wait_gone(e["pid"], self.EXIT_WAIT):
                        self.put_to_sleep(name, e, "idle past exit threshold")
                    else:
                        fname = f"{self.IDLE_CHECK}{int(self.now())}.md"
                        inbox = self.mail_dirs(e["mail"])[0]
                        self.ports.files.ensure_folder(inbox)
                        self.ports.files.write_text(
                            inbox / fname, "Are you idle? Reply `idle` or `busy` in one word.\n"
                        )
                        e["pending_exit"] = fname
                        self.log(f"{name}: idle past exit threshold, still running; sent {fname}")
                    continue
                if idle >= self.COMPACT_AFTER:
                    tried = e.get("compact_try")
                    if tried and tried > self.last_activity(e):
                        count = self.compact_count(e)
                        if count is not None and count > e.get("compact_count_at_try", 0):
                            if not e.get("compacted_at") or e["compacted_at"] < tried:
                                e["compacted_at"] = tried
                                self.log(f"{name}: compaction confirmed")
                            continue
                        if count is None:
                            continue  # no transcript to check; one attempt per idle stretch
                        e["compact_fail"] = e.get("compact_fail", 0) + 1
                        self.log(f"{name}: compaction not seen; retrying")
                    e["compact_count_at_try"] = self.compact_count(e) or 0
                    e["compact_try"] = self.now()
        return 0

    def compact_count(self, e):
        path = e.get("transcript")
        if not path or not self.ports.files.exists(Path(path)):
            return None
        text = self.ports.files.read_text(Path(path), errors="replace")
        return sum(text.count(m) for m in self.COMPACT_MARKERS)

    def log(self, msg):
        print(f"{self.stamp()} {msg}", flush=True, file=self.ports.stdout())

    def make_target(self, swt, target):
        if swt and self.ports.files.is_dir(Path(swt)):
            r = self.ports.run(["make", "-C", swt, target], capture_output=True, text=True)
            self.log(f"make {target} in {swt}: exit {r.returncode}")

    def now(self):
        return self.ports.clock.now()

    def put_to_sleep(self, name, e, how):
        self.make_target(e.get("swt"), "clean")
        e.update(state="asleep", asleep_since=self.stamp(), slept_by=how, pending_exit=None, pid=None, birth=None)
        self.log(f"{name}: asleep ({how})")

    @contextlib.contextmanager
    def registry(self, args):
        path = self.registry_path(args)
        self.ports.files.ensure_folder(path.parent)
        with self.locked(str(path) + ".lock", truncate=True):
            data = json.loads(self.ports.files.read_text(path)) if self.ports.files.exists(path) else {"sessions": {}}
            yield data
            tmp = path.with_suffix(".tmp")
            self.ports.files.write_text(tmp, json.dumps(data, indent=1, sort_keys=True) + "\n")
            self.ports.files.move_atomic(tmp, path)

    def registry_path(self, args):
        p = getattr(args, "registry", None) or self.ports.env.get(env_name("CODETEAM_REGISTRY"))
        if not p:
            sys.exit(f"set --registry or {env_name('CODETEAM_REGISTRY')}")
        return Path(p)

    def stamp(self, t=None):
        return dt.datetime.fromtimestamp(t or self.now()).astimezone().isoformat(timespec="seconds")
