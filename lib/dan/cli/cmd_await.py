from types import SimpleNamespace

from .cmd_watch import cmd_watch


def cmd_await(ports, team, rt, a):
    """`await MANIFEST LANE FEATURE`: the line role files render from `{{cmd_await}} {{lane}} F`. It is v1's
    wait record (the lane's awaits file, which v1's push-up reads in tell_waiting_lanes to NOTE the lane), so
    it calls v1's cmd_await. The one-name form `await MANIFEST NAME` is the old watch alias, kept for any caller."""
    if a.feature:
        ports.record_wait(ports.channels(team), SimpleNamespace(lane=a.name, feature=a.feature))
    else:
        cmd_watch(ports, team, rt, a)
