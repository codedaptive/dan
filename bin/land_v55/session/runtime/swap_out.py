from __future__ import annotations

host: object  # bin/codeteam's namespace, set by bind in land_v55/session/__init__.py before this file runs


def swap_out(t, team, n, now):
    """/exit a done lane to free its slot; True once it is asleep. Never a kill:
    a lane that does not leave keeps its slot and the tick's idle rules apply."""
    reg = host.load_json(host.registry_file(t), {})
    e = reg.get(n, {})
    if host.done_quiet_min(t, team, n, e, now) is None:
        return False
    if not host.type_checked(t, team, n, e, "/exit", stop=True):
        return False
    rt = host._rt()
    if not rt.wait_gone(e["pid"], 3):
        host.type_checked(t, team, n, e, "", stop=True)
    if not rt.wait_gone(e["pid"], 15):
        host.say_line(f"{n}: did not exit for the lane cap; left awake")
        return False
    with host.registry_txn(t) as fresh:
        if fresh.get(n, {}).get("launched_at") == e.get("launched_at"):
            host.put_to_sleep(t, team, n, fresh[n], "lane cap swap")
    return True
