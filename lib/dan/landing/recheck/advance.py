import sys
from functools import partial

from dan.landing.landing.workspace import Lock
from dan.landing.positions.guard import positions_hold
from dan.landing.review.ended import finish_ended_folders
from dan.landing.review.idle import clean_idle
from dan.landing.review.reports import halted
from dan.landing.shared.cache import cache_shell, generated_cache
from dan.landing.shared.records import open_records
from dan.landing.validation.queue import drive_buildq_restart
from dan.landing.validation.services import runner_restart
from dan.ports.landing import LandingPorts
from dan.zone.storage import children


def sweep_cache_shells(team, *, ports: LandingPorts) -> None:
    """Delete each request-folder shell <team.root>/wo/<zone>/<name> (a real directory) that no open work order's
    record names and that holds only generated entries (generated_cache), or nothing; print one line naming a shell
    that holds anything else, which it keeps. A folder an open record's tree names is left, silently. The entries
    are judged before the records are read: wo_cut_folder saves a record before ccwuji makes its folder, so a folder cut
    after the judging is already named."""
    wo_root = team.root / "wo"
    if not ports.files.is_dir(wo_root):
        return
    for zone in sorted(children(wo_root, ports=ports)):
        if ports.files.is_link(zone) or not ports.files.is_dir(zone):
            continue
        for tree in sorted(children(zone, ports=ports)):
            if ports.files.is_link(tree) or not ports.files.is_dir(tree):
                continue
            shell = cache_shell(ports, tree)
            named = {ports.files.resolve(rec["tree"]) for _, rec in open_records(ports, team) if rec.get("tree")}
            if ports.files.resolve(tree) in named:
                continue
            if shell:
                ports.files.remove_tree(tree)
                continue
            other = sorted(entry.name for entry in children(tree, ports=ports) if not generated_cache(ports, entry))
            print(f"kept {tree}: no open work order names it, and it holds {', '.join(other[:10])}", flush=True)


def queue_maintenance(team, once: bool, last_clean: float, *, ports: LandingPorts) -> float:
    """Each hour, clean idle folders, finish ended ones and sweep empty shells, each on its own, so one failing stops
    neither the others nor the zone moves; --once does none. Returns when the last clean ran."""
    if once or ports.clock.now() - last_clean <= 3600:
        return last_clean
    last_clean = ports.clock.now()
    for name, step in (("clean_idle", partial(clean_idle, ports=ports)),
                       ("finish_ended_folders", partial(finish_ended_folders, ports=ports)),
                       ("sweep_cache_shells", partial(sweep_cache_shells, ports=ports))):
        try:
            step(team)
        except (Exception, SystemExit) as ex:
            print(f"{name}: {type(ex).__name__}: {ex}", file=sys.stderr, flush=True)
    return last_clean


def advance_moves(team, *, ports: LandingPorts) -> None:
    """Retry the zones a publish put off, left conflicted, saw ccwuji refuse or failed to move, when retry_gates_open
    says so (SPEC v5.5 §9), before the landing lock, so a pass does not wait on another process's landing. Then check
    the guarded refs under the lock (positions_hold), which records them on a first run and tells the orchestrator once
    of a ref moved outside this tool."""
    if ports.retry_gates_open(team):
        ports.retry_zone_moves(team)
    with Lock(ports, team):
        positions_hold(ports, team)


def cmd_queue_run(team, a, *, ports: LandingPorts):
    """Run the team's housekeeping passes: restart checks, the hourly folder work and the zone moves still owed. A
    halted team idles."""
    ports.line_buffered_stdout()
    last_clean = 0
    while True:
        drive_buildq_restart(ports, team)
        if runner_restart(ports, team, "queue-run"):
            return
        pause = 30
        if not halted(team, ports=ports):
            last_clean = queue_maintenance(team, a.once, last_clean, ports=ports)
            if runner_restart(ports, team, "queue-run"):
                return
            advance_moves(team, ports=ports)
            pause = int(team.c("poll_s", 15))
        if a.once:
            return
        ports.clock.sleep(pause)
