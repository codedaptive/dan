from __future__ import annotations

from dan.runtime.launch import Launch
from dan.runtime.output import Output
from dan.runtime.patrol import Patrol
from dan.runtime.records import Records
from dan.runtime.registry import Registry
from dan.runtime.sleep import Sleep

import weakref
from pathlib import Path

from dan.ports.session import RuntimePorts, Session
from dan.runtime.api_resume.resume import resume_api_stalled


def cmd_wake(session: Session, t, args):
    """Cron, each minute. An asleep session with a message waiting: make warm
    in its worktree, then a fresh launch. A HALTED file beside the registry
    keeps the whole team down: mail waits in the inboxes until it is removed."""
    ports = session.ports
    halted = Registry.registry_file(t).parent / "HALTED"
    if ports.files.exists(halted):
        return
    # One wake at a time. Launches are paced, so a run can outlast the minute;
    # a second wake reading the registry meanwhile saw lanes the first had not
    # reached yet as asleep and launched them again (2026-10-20: QueueKit x3,
    # SubstrateTypes x2), and its stale save erased the pids launch recorded.
    lock = cron_lock(session, t, wait=False)
    if lock is None:
        return
    team = Records.load_team(session, t)
    Registry.settle_launching(session, t, team)
    resume_api_stalled(session, t, team, Records.load_json(session, Registry.registry_file(t), {}), dry_run=getattr(args, "plan", False))
    # A cap on lanes awake at once: 40 lanes waking together drove the load average
    # to 270 (2026-10-22). team/max-awake-lanes (a number) overrides max_awake_lanes
    # in the manifest; none means no cap. Staff are never capped.
    cap = t.m.get("max_awake_lanes")
    capf = Registry.registry_file(t).parent / "max-awake-lanes"
    if ports.files.exists(capf):
        try:
            cap = int(ports.files.read_text(capf).split()[0])
        except (ValueError, IndexError):
            pass
    # First come, first served: the lane whose oldest message has waited longest goes
    # first (it was alphabetical). At the cap, the done lane quiet longest is put to
    # sleep to make room; a lane with a lead, queued work or mail is never moved.
    now = ports.clock.now()
    order = []
    for n in Records.load_json(session, Registry.registry_file(t), {}):
        w = Patrol.oldest_waiting(session, t, n)
        if w is not None:
            order.append((w, n))
    plan = getattr(args, "plan", False)
    for _, n in sorted(order):
        # Fresh read per lane: launch writes the registry.
        reg = Records.load_json(session, Registry.registry_file(t), {})
        e = reg.get(n, {})
        if e.get("state") != "asleep" or not t.managed(n) or not Sleep.waiting_files(session, t, n):
            continue
        # team/held/<name>: Bob keeps this session asleep (quota); its mail waits.
        if ports.files.exists(Registry.registry_file(t).parent / 'held' / n):
            if plan:
                print(f"held {n}: team/held/{n}", file=session.ports.stdout())
            continue
        if cap is not None and n in team["lanes"]:
            awake = sum(1 for k, x in reg.items() if k in team["lanes"] and
                        (x.get("state") == "launching" or (x.get("state") == "awake" and Registry._rt(session).alive(x.get("pid")))))
            if awake >= int(cap):
                done = sorted(((q, k) for k, x in reg.items()
                               if (q := Patrol.done_quiet_min(session, t, team, k, x, now)) is not None), reverse=True)
                if not done:
                    if plan:
                        print(f"wait {n}: cap {cap} full, no lane done", file=session.ports.stdout())
                    continue
                if plan:
                    print(f"swap: sleep {done[0][1]} (done, quiet {done[0][0]:.0f} min), wake {n}", file=session.ports.stdout())
                    continue
                if not Patrol.swap_out(session, t, team, done[0][1], now):
                    continue
                Output.say_line(session, f"{n}: woken in the slot of {done[0][1]} (lane cap {cap})")
        if plan:
            print(f"wake {n}", file=session.ports.stdout())
            continue
        cwd = Launch.launch_target(session, t, team, n)[0]
        if n in team["lanes"]:
            r = ports.proc.capture(['make', 'warm'], cwd=cwd)
            Output.say_line(session, f"{n}: make warm exit {r.returncode}")
        with Registry.registry_txn(session, t) as reg:
            if reg.get(n, {}).get("state") != "asleep":
                continue
            reg[n].update(state="launching", launching_since=ports.clock.now())
        ports.proc.run(["/bin/sh", "-c", f"{t.cmd('launch')} {n}"], capture="inherit", stdin=None)


def cron_lock(session: Session, t, wait=True):
    """The lock wake and tick share, so neither saves a stale registry over the
    other. Held until the process exits. With wait=False, None when it is held."""
    ports = session.ports
    path = Registry.registry_file(t).parent / "cron.lock"
    token = ports.files.lock(path, timeout=None if wait else 0, mode=0o666)
    return None if token is None else CronLock(ports.files, token)


class CronLock:
    """Release when the tick or wake drops its handle, just like the former open file."""

    def __init__(self, files, token):
        self._release = weakref.finalize(self, files.unlock, token)

    def close(self):
        self._release()


def run_elsewhere(ports: RuntimePorts, t, agents=None, teams=None) -> str | None:
    """The team's manifest of record, when this checkout's teams/<x>.toml is only a copy of a team another checkout's
    tools run: the team's launchd land job (the LABEL_PREFIX one when it reads, else the OLD_LABEL_PREFIX one) names
    that checkout's bin/codeteam-land and a manifest there (the watchdog's runs_from rule). None for a manifest
    outside this checkout's teams/, a team with no land job, or a job that runs this checkout's tool on this manifest.
    Cron's jobs stand aside for such a team (Orc-Codeteam-jj #4273):
    mortar runs codeteam-jj's loop and runners (creator #4155), production's teams/mortar.toml is a stale copy without
    [land] enabled, and its hourly sweep would remove worktrees and branches in mortar's repository by v1 rules; its minute wake
    would start this checkout's loop on that copy if mortar's died."""
    import plistlib
    manifest = ports.files.resolve(Path(t.manifest))
    if manifest.parent != ports.files.resolve(Path(teams or ports.checkout / 'teams')):
        return None
    from dan.model.jobs import OLD_PREFIX as OLD_LABEL_PREFIX
    from dan.model.jobs import PREFIX as LABEL_PREFIX
    # An unreadable new-prefix job must not hide the old-prefix one (as runner_jobs reads them).
    for prefix in (LABEL_PREFIX, OLD_LABEL_PREFIX):
        try:
            job = Path(agents or ports.agents) / f"{prefix}.codeteam-land.{manifest.stem}.plist"
            args = [str(a) for a in plistlib.loads(ports.files.read_bytes(job)).get("ProgramArguments", [])]
            break
        except Exception:               # no job, or one that does not read as a plist: try the next prefix
            continue
    else:                               # neither reads: this checkout's team
        return None
    land = next((Path(a) for a in args if Path(a).name == "codeteam-land"), None)
    other = next((Path(a) for a in args if a.endswith(".toml")), None)
    if land is None or other is None or ports.files.resolve(land).parent.parent == ports.checkout or ports.files.resolve(other) == manifest:
        return None
    return str(other)
