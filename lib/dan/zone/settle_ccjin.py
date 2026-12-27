"""Settle a fallback run's job on a ccjin team, from its exit alone (SPEC-build-job-exit §3)."""
from collections.abc import Mapping

from dan.zone.update_job import update_job

# Opens with the words of buildq's runner's reason for a ccjin run it settles broken (buildq's goes on to list the exits
# that give no verdict), so a reader of either settle sees the same cause.
NO_VERDICT_REASON = "ccjin gave no pass or fail verdict"


def settle_ccjin(q, ticket, rc, exits: Mapping, *, when, ports):
    if rc in (0, 1):
        return update_job(q, ticket, when=when, if_stopped=exits, state="done", finished=ports.clock.now(), **exits,
                          result="PASS" if rc == 0 else "FAIL", ports=ports)
    return update_job(q, ticket, when=when, if_stopped=exits, state="broken", finished=ports.clock.now(), **exits,
                      reason=NO_VERDICT_REASON, ports=ports)
