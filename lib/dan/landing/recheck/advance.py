import sys
from contextlib import nullcontext
from functools import partial

from dan.landing.comment_only.entries import entry_members
from dan.landing.landing.workspace import Lock
from dan.landing.positions.guard import positions_hold
from dan.landing.queue.entries import (
    entries,
    entry_current,
    prune_queue,
    queue_priorities,
    read_entries,
)
from dan.landing.queue.followups import zone_session
from dan.landing.review.ended import finish_ended_folders
from dan.landing.review.features import features_due_locked
from dan.landing.review.idle import clean_idle
from dan.landing.review.idle_sweep import sweep_idle_folders
from dan.landing.review.idle_sweep_due import idle_sweep_due
from dan.landing.review.merge import land_entry
from dan.landing.review.reports import halted
from dan.landing.review.retire import remove_finished_v54_trees
from dan.landing.shared.cache import cache_shell, generated_cache
from dan.landing.shared.commands import REFUSED
from dan.landing.shared.exit_on_term import Terminated, stop_sweep
from dan.landing.shared.slot_source import slot_source
from dan.landing.validation.queue import drive_buildq_restart
from dan.landing.validation.services import runner_restart
from dan.manifest.landing import jin2
from dan.ports.landing import LandingPorts
from dan.review.batches import ready_batch
from dan.zone.storage import children

QUEUE_RUN_SOURCE = "ting-queue-run"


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
            named = {ports.files.resolve(rec["tree"]) for _, rec in ports.open_orders.open_records(team) if rec.get("tree")}
            if ports.files.resolve(tree) in named:
                continue
            if shell:
                ports.files.remove_tree(tree)
                continue
            other = sorted(entry.name for entry in children(tree, ports=ports) if not generated_cache(ports, entry))
            print(f"kept {tree}: no open work order names it, and it holds {', '.join(other[:10])}", flush=True)


def queue_maintenance(team, once: bool, last_house: float, last_clean: float, *, ports: LandingPorts) -> tuple[float, float]:
    if once or ports.clock.now() - last_house > 60:
        last_house = ports.clock.now()
        prune_queue(team, ports=ports)
        try:
            features_due_locked(team, ports=ports)
        except Exception as ex:
            print(f"features_due: {type(ex).__name__}: {ex}", file=sys.stderr, flush=True)
    if not once and ports.clock.now() - last_clean > 3600:
        last_clean = ports.clock.now()
        steps = [("clean_idle", partial(clean_idle, ports=ports)),
                 ("finish_ended_folders", partial(finish_ended_folders, ports=ports)),
                 ("remove_finished_v54_trees", partial(remove_finished_v54_trees, ports=ports)),
                 ("sweep_cache_shells", partial(sweep_cache_shells, ports=ports))]
        if idle_sweep_due(team, ports=ports):
            steps.append(("sweep_idle_folders", partial(sweep_idle_folders, ports=ports)))
        try:
            with ports.term_handlers(stop_sweep):
                for name, step in steps:
                    try:
                        step(team)
                    except (Exception, SystemExit) as ex:
                        print(f"{name}: {type(ex).__name__}: {ex}", file=sys.stderr, flush=True)
        except Terminated as stop:
            raise SystemExit(128 + stop.signum) from stop
    return last_house, last_clean


def advance_queue(team, *, ports: LandingPorts) -> bool:
    """One step of queue-run, its identity retained for the runner's restart notice. The queue is taken in priority
    order (queue_priorities: land-next's entries first, then each class), then queue order, a stable sort (D575). A
    ready owed entry whose members' branches moved past their queued tips is held first (lane_hold_moved_owed), so it is
    not taken and the rest of its batch lands. The first ready entry queued without the owed integration step lands
    alone under Lock (ready_batch). Otherwise every ready entry that owes it goes to queue_batch as one batch, in that
    order: its integration step once, then Stage 4. On a failure, the entries whose diff holds code on the failure's
    path, from the run's record, go back to their zones and the rest land (rule 13, D554).
    queue_batch runs after Lock is released, since its tests run for a long time and it takes Lock itself to land.
    Before it takes Lock, a pass under [land] v55 with no restart pending and integration and base on their recorded
    positions (retry_gates_open, which only reads) retries the zones a publish put off, left conflicted, saw ccwuji
    refuse or failed to move (§9.3), so it does not wait on another process's landing: each listed zone that has a
    folder or a zone/<zone> branch is tried onto base again (one put off, conflicted, refused or failed again stays
    listed; one already at base, not published, marked or held, leaves the record untried), except a refused one
    whose refused_key is unchanged, which stays listed untried (while the published zone is such a one, so do the
    zones it would be moved with; those the record marks published still move alone), and a zone with neither that
    holds a failure or a conflicted or refused move stays listed, unmoved, until one returns or a publish's zones
    omit it (a put-off one with neither leaves the record). Under Lock it lands nothing while a restart is pending
    or, under [land] v55, while integration or base is off its recorded position (positions_hold). A publish made
    under Lock moves its zones once Lock is released, in this process before this call goes on or returns
    (moves_after_lock): another process can land meanwhile, but this process's next pass starts after the moves."""
    from dan.model.jin_index_unavailable import JinIndexUnavailable

    prune_queue(team, ports=ports)
    if ports.retry_gates_open(team):
        ports.retry_zone_moves(team)
    try:
        with ports.moves_after_lock(team), Lock(ports, team):
            if ports.files.exists(team.dir / "restart" / "queue-run.json"):
                return False
            if positions_hold(ports, team):
                return False
            queued = read_entries(entries(team, ports=ports), ports=ports)
            ports.lane_hold_moved_owed(queued, entry_current, lambda p, e: ports.lane_hold_moved(team, p, e, entry_members(e),
                                                                                     zone_session, ports.lane_branch_head))
            priorities = queue_priorities(team, queued, ports=ports)
            alone, batch = ready_batch(sorted(queued.items(), key=lambda item: priorities[item[0]]))
            if alone is not None:
                team._restart_job = (ports.clock.now(), lambda: f"Stage 4 landing of {queued[alone]['wo']}")
                with ports.jin_operation(ports.clock.new_sid()) if jin2(team.m) else nullcontext():
                    return land_entry(team, alone, ports=ports) != REFUSED
            if not batch:
                return False
            team._restart_job = (ports.clock.now(), lambda: "Stage 2 integration step and Stage 4 landing of "
                                                      + ", ".join(queued[p]["wo"] for p in batch))
        with ports.jin_operation(ports.clock.new_sid()) if jin2(team.m) else nullcontext():
            return ports.queue_batch(team, batch)
    except JinIndexUnavailable:
        return False


def queue_idle_poll(team, *, ports: LandingPorts) -> float | None:
    if halted(team, ports=ports):
        return 30
    return None


def cmd_queue_run(team, a, *, ports: LandingPorts):
    ports.line_buffered_stdout()
    last_house = last_clean = 0
    while True:
        drive_buildq_restart(ports, team)
        if runner_restart(ports, team, "queue-run"):
            return
        pause = queue_idle_poll(team, ports=ports)
        if pause is not None:
            if a.once:
                return
            ports.clock.sleep(pause)
            continue
        last_house, last_clean = queue_maintenance(team, a.once, last_house, last_clean, ports=ports)
        if runner_restart(ports, team, "queue-run"):
            return
        team._restart_job = None
        with slot_source(QUEUE_RUN_SOURCE):
            advanced = advance_queue(team, ports=ports)
        if runner_restart(ports, team, "queue-run", team._restart_job):
            return
        if a.once:
            return
        if advanced:
            continue
        ports.clock.sleep(int(team.c("poll_s", 15)))
