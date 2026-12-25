from dan.scheduler.queue_refresh import queue_compaction
from dan.scheduler.refresh_in_progress import refresh_in_progress


def cmd_compact_now(ports, team, rt, a):
    """Queue the same turn-end compaction as the context hook, unless a refresh is already under way."""
    s = team.managed(a.name)
    if not s:
        raise SystemExit(f"unknown session {a.name}")
    if refresh_in_progress(rt, team.load_state().get(s.key, {})):
        rt.log(f"{s.display}: the loop's refresh is in progress; /compact not queued")
        return
    team.update_state(s.key, queue_compaction(rt.store, s, rt.clock.now()))
    rt.log(f"{s.display}: /compact and the resume line queued; the loop sends /compact at turn end")
