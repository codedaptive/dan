import copy

from dan.policy.at_input import AT_INPUT
from dan.scheduler.constants import STOP_WAIT_S
from dan.scheduler.listed_seats import listed_seats
from dan.scheduler.recorded_address import recorded_address
from dan.scheduler.unknown_owner_line import unknown_owner_line
from dan.scheduler.wait_ended import wait_ended

RESTART_GRACE_S = 300


def cmd_sleep(ports, team, rt, a):
    s = team.managed(a.name)
    if not s:
        raise SystemExit(f"unknown session {a.name}")
    st = team.load_state()
    base = copy.deepcopy(st)
    status = listed_seats(rt.terminals, team, st)[s.key][0]
    restarted_ago = ports.clock.now() - (st.get(s.key, {}).get("starting_at") or 0)
    if status == "absent":
        ports.out(unknown_owner_line(rt.terminals, team.product, s, st.get(s.key, {})) or f"{s.display}: not running")
    elif restarted_ago < RESTART_GRACE_S:
        ports.out(f"{s.display}: the loop restarted it {int(restarted_ago)} s ago, so it is not ended now; "
              f"run sleep again after {RESTART_GRACE_S // 60} minutes")
    elif status in AT_INPUT or a.force:
        _stop_and_wait(ports, team, rt, s, st, base, a.force)
    else:
        ports.out(f"{s.display} is {status}: not ended, and nothing is queued; run sleep again once it is idle, "
              f"or use --force to end it now (its background agents with it)")


def _stop_and_wait(ports, team, rt, s, st, base, force):
    stopped = rt.stop(s, st, "asked" if force else "sleep")
    if not stopped:
        ports.out(_left_running_line(ports, s, st, base, force))
    elif force:
        ports.out(f"{s.display}: /exit sent; it ends with its background work")
    else:
        ports.out(f"{s.display}: /exit sent; it ends, or is left running if background work is running "
                  f"(--force ends it with its work)")
    team.save_state(st, base)
    if stopped and (address := recorded_address(st[s.key])) is not None:
        if wait_ended(rt.terminals, ports.clock, [address], STOP_WAIT_S):
            ports.out(f"{s.display}: still running after {STOP_WAIT_S} s")
        else:
            ports.out(f"{s.display}: ended")


def _left_running_line(ports, s, st, base, force):
    """Why rt.stop left the session running. An unforced stop held for its background work (bg_until set or
    moved by this stop, or a hold still running) is named as that. A forced stop's own answer is Exit and stop
    tasks and sets no hold. Every other cause, an exit question gone before it was answered among them (rt.stop
    puts the record back), gets the generic line."""
    bg_until = st.get(s.key, {}).get("bg_until") or 0
    held = bg_until > (base.get(s.key, {}).get("bg_until") or 0)
    if not force and (held or bg_until > ports.clock.now()):
        return f"{s.display}: left running: background work is running in it; --force ends it with its work"
    return (f"{s.display}: not ended (unsent text in its input box, a permission prompt, its pane shows a "
            f"subagent's view, the terminal refused /exit, or its exit question went before it "
            f"was answered); try again")
