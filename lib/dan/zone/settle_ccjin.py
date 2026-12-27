"""Settle a fallback run's job on a ccjin team, from its exit alone (SPEC-build-job-exit §3)."""
from collections.abc import Mapping

from dan.zone.update_job import update_job

# Opens with the words of buildq's runner's reason for a ccjin run it settles broken (buildq's goes on to list the exits
# that give no verdict), so a reader of either settle sees the same cause.
NO_VERDICT_REASON = "ccjin gave no pass or fail verdict"


def settle_ccjin(q, ticket, rc, exits: Mapping, *, when, ports):
    """The job has no record, ccjin's receipts being the record: rc 0 settles it done PASS, 1 done FAIL, and any other
    exit or a signal broken with NO_VERDICT_REASON as its reason. exits (the caller's exit_fields of rc: its exit and
    exit_reason) are kept either way. Written only while the job is still in state `when`. update_job's answer: the
    updated job, None or STALLED."""
    if rc in (0, 1):
        return update_job(q, ticket, when=when, state="done", finished=ports.clock.now(), **exits,
                          result="PASS" if rc == 0 else "FAIL", ports=ports)
    return update_job(q, ticket, when=when, state="broken", finished=ports.clock.now(), **exits,
                      reason=NO_VERDICT_REASON, ports=ports)
