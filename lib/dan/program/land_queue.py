"""Compose the collaborators used by the integration queue."""
from functools import partial
from types import SimpleNamespace

from dan.failures.failing_test_names import failing_test_names
from dan.failures.integration import integration_send_back
from dan.integration.land_one import land_one
from dan.integration.moved_line import moved_line
from dan.integration.queue_batch import queue_batch
from dan.integration.recheck_slow_report import recheck_slow_report
from dan.landing.comment_only.entries import entry_members
from dan.landing.landing.steps import step_results
from dan.landing.landing.workspace import Lock, team_env
from dan.landing.owners.paths import fix_forward_owner
from dan.landing.queue.entries import entry_path, prune_queue
from dan.landing.queue.followups import report_slow_tests, step_owner, zone_session
from dan.landing.queue.timing import (
    SLOW_TESTS_LIMIT_S,
    is_test_step,
    slow_tests_flag,
    slow_tests_note,
    stage2_record,
    step_run_seconds,
)
from dan.landing.recheck.results import (
    CheckoutFailed,
    itest_checkout,
    keep_recheck_logs,
    recheck_steps,
)
from dan.landing.review.conflicts import conflicting_landings, landing_conflict
from dan.landing.review.findings import (
    FindingsLock,
    all_findings,
    load_findings,
    save_findings,
)
from dan.landing.review.merge import land_entry, merge_landing_member
from dan.landing.review.records import feature_of, landed_rec
from dan.landing.shared.commands import CONFLICT, GATE, REFUSED, die, now, out
from dan.landing.validation.stages import stage_admit
from dan.model.errors import ProcessError, TextError
from dan.program.landing_commands import native_errors
from dan.review.batches import batch_tree
from dan.timefmt.intervals import test_run_s


def batch_services(ports, batch_callees):
    batch = SimpleNamespace(
        files=ports.files, error=ports.error,
        CONFLICT=CONFLICT,
        CheckoutFailed=CheckoutFailed,
        FindingsLock=partial(FindingsLock, ports=ports),
        GATE=GATE,
        Lock=partial(Lock, ports),
        REFUSED=REFUSED,
        all_findings=partial(all_findings, ports=ports),
        batch_callees=batch_callees,
        batch_tree=batch_tree,
        conflicting_landings=partial(conflicting_landings, ports=ports),
        die=partial(die, ports),
        entry_members=entry_members,
        entry_path=partial(entry_path, ports=ports),
        failing_test_names=failing_test_names,
        feature_of=feature_of,
        fix_forward_owner=partial(fix_forward_owner, ports),
        integration_send_back=integration_send_back,
        is_test_step=is_test_step,
        itest_checkout=partial(itest_checkout, ports=ports),
        itest_lock=ports.itest_lock,
        keep_recheck_logs=partial(keep_recheck_logs, ports=ports),
        keep_stage2_records=ports.keep_stage2_records,
        land_entry=partial(land_entry, ports=ports),
        landed_rec=partial(landed_rec, ports=ports),
        landing_conflict=partial(landing_conflict, ports=ports),
        lane_branch_head=ports.lane_branch_head,
        lane_entry_moved=ports.lane_entry_moved,
        load_findings=partial(load_findings, ports=ports),
        merge_landing_member=partial(merge_landing_member, ports=ports),
        now=partial(now, ports),
        out=partial(out, ports),
        prune_queue=partial(prune_queue, ports=ports),
        queue_batch=queue_batch,
        recheck_at=ports.recheck_at,
        recheck_steps=partial(recheck_steps, ports=ports),
        report_slow_tests=partial(report_slow_tests, ports=ports),
        save_findings=partial(save_findings, ports=ports),
        slow_tests_flag=slow_tests_flag,
        stage2_record=stage2_record,
        stage_admit=partial(native_errors, (ProcessError, TextError), stage_admit, ports),
        step_owner=partial(step_owner, ports=ports),
        step_results=partial(step_results, ports),
        step_run_seconds=step_run_seconds,
        team_env=partial(team_env, ports),
        test_run_s=test_run_s,
        zone_session=zone_session,
        SLOW_TESTS_LIMIT_S=SLOW_TESTS_LIMIT_S,
        slow_tests_note=slow_tests_note,
    )
    return SimpleNamespace(
        land_one=partial(land_one, land=batch),
        queue_batch=partial(queue_batch, land=batch),
        moved_line=lambda team, wo, row, state: moved_line(team, wo, row, batch, state),
        recheck_slow_report=lambda team, flag, row: recheck_slow_report(team, batch, flag, row),
    )
