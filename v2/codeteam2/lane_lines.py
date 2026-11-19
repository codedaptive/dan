"""The patrol's lines for one lane, from v1's reading of its ledger (`lane_work`) and the lane's herdr state."""

READY = ("idle", "done")


def lane_lines(t, n, r, status, st, pending, now, idle_min) -> list[str]:
    """Lane n's patrol lines, in order: IDLE WITH WORK, DEAD LEAD, SERIAL, parked rows, ASLEEP WITH WORK. t: v1's team;
    r: the lane's manifest entry; status: key -> herdr state; st: the loop's state per session; pending: mail waiting
    per key; idle_min: minutes idle before a lane with work is named."""
    from .team import v1
    rows, active, dead, parked, queued = v1.lane_work(t, n, r, now)
    if not rows:
        return []
    out = []
    s = status.get(n, "absent")
    awake = s != "absent"
    quiet = (now - (st.get(n, {}).get("state_since") or now)) / 60 if s in READY else 0
    if awake and quiet >= idle_min and not active and (queued or dead) and not pending.get(n):
        out.append(f"{n}: IDLE WITH WORK, idle {quiet:.0f} min, {len(queued)} queued ({', '.join(queued[:3])})")
    for d in dead:
        out.append(f"{n}: DEAD LEAD on {d}, its worktree untouched {v1.PATROL_DEAD_MIN}+ min and nothing running in it")
    if awake and len(queued) >= 2 and len(active) <= 1 and quiet < idle_min:
        out.append(f"{n}: SERIAL, {len(active)} lead running and {len(queued)} queued ({', '.join(queued[:4])})")
    if parked:
        # The patrol skips a waiting row by the stage words only on a landing team; elsewhere by an awaited
        # feature the stage names (lane_work).
        hint = ('stage it "waits for <what>"' if v1.landing(t)
                else 'await its feature and stage it "waiting <feature>"')
        out.append(f"{n}: {parked} ledger row(s) past queued with no live lead for a day or more; close or "
                   f"requeue them (a row that waits on purpose: {hint}; a running lead's row names its tree)")
    if not awake and queued and not pending.get(n):
        out.append(f"{n}: ASLEEP WITH WORK, {len(queued)} queued and no mail to wake it")
    return out
