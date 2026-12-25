"""The landing CLI's verbs and their argument conventions."""
from functools import partial

from dan.landing.approval.accept import cmd_approve
from dan.landing.approval.fold import cmd_fold
from dan.landing.approval.inspect import cmd_fix_folder, cmd_show
from dan.landing.approval.preview import cmd_would_merge
from dan.landing.approval.returns import cmd_sent_back_drop
from dan.landing.approval.send_back import cmd_send_back
from dan.landing.approval.squash import cmd_squash
from dan.landing.approval.withdraw import cmd_squash_withdraw
from dan.landing.checks.command import cmd_tool_check
from dan.landing.checks.g7 import cmd_g7_run
from dan.landing.checks.reach_answer import cmd_reach_answer
from dan.landing.checks.slots import cmd_g7_check
from dan.landing.documents.queue import (
    cmd_docs_done,
    cmd_docs_next,
    cmd_docs_review_count,
)
from dan.landing.documents.squash import cmd_docs_land
from dan.landing.findings.counts import cmd_findings_count
from dan.landing.findings.store import rekind_finding
from dan.landing.folders.command import cmd_folder_widen
from dan.landing.folders.docs_close_command import cmd_docs_close
from dan.landing.folders.join import cmd_join
from dan.landing.folders.remove import cmd_folder_remove
from dan.landing.folders.set_command import cmd_set
from dan.landing.folders.setup import cmd_ensure_ccwuji
from dan.landing.folders.zit import cmd_zit
from dan.landing.folders.zone_push_command import cmd_zone_push
from dan.landing.hook.attributes import cmd_install_hook
from dan.landing.land_files import DRAIN_CHECK
from dan.landing.landing.backout import cmd_back_out
from dan.landing.landing.change import cmd_land_change
from dan.landing.landing.drain import cmd_drain_check
from dan.landing.landing.verdict import cmd_land_verdict
from dan.landing.moves.cmd_zone_moves import cmd_zone_moves
from dan.landing.positions.file_fix_forwards import cmd_file_fix_forwards
from dan.landing.positions.guard import cmd_accept_positions
from dan.landing.positions.sync import cmd_keep_sync
from dan.landing.publication.backfill import cmd_backfill_wos
from dan.landing.queue.commands import (
    cmd_land_cancel,
    cmd_land_hold,
    cmd_land_next,
    cmd_wo_retire,
)
from dan.landing.queue.display import cmd_queue
from dan.landing.queue.submit import cmd_land
from dan.landing.recheck.advance import cmd_queue_run
from dan.landing.recheck.commands import cmd_land_one, cmd_revert
from dan.landing.recheck.runner import cmd_recheck_run
from dan.landing.review.documents import cmd_doc_fix
from dan.landing.review.features import cmd_feature_done
from dan.landing.review.filing import cmd_finding
from dan.landing.review.findings import cmd_finding_drop, cmd_findings
from dan.landing.review.layers import cmd_layers
from dan.landing.review.orders import cmd_wo_hold, cmd_wo_tag
from dan.landing.review.reports import cmd_first_time
from dan.landing.review.retry_known_failure import retry_known_failure
from dan.landing.review.reviewed import cmd_reviewed
from dan.landing.review.validation import cmd_validate_suite
from dan.landing.runners.service import cmd_service
from dan.landing.shared.native_errors import native_errors
from dan.landing.shared.proof_command import proof_command
from dan.landing.v2_move.migrate import cmd_migrate
from dan.landing.validation.bisect import cmd_alpha_bisect
from dan.landing.validation.install import cmd_alpha_install
from dan.landing.validation.promotion import cmd_promote
from dan.landing.validation.reservations import cmd_host_release, cmd_host_reserve
from dan.landing.validation.runner import cmd_validate_run
from dan.landing.wo_trees.cut import cmd_wo_cut
from dan.landing.wo_trees.pull import cmd_wo_pull
from dan.model.errors import FileError, ProcessError, TextError


def commands(ports):
    return {
        "wo-cut": partial(cmd_wo_cut, ports),
        "wo-pull": partial(cmd_wo_pull, ports),
        "land": partial(cmd_land, ports=ports),
        "queue": partial(cmd_queue, ports=ports),
        "queue-run": partial(cmd_queue_run, ports=ports),
        "recheck-run": partial(cmd_recheck_run, ports=ports),
        "land-one": partial(cmd_land_one, ports=ports),
        "land-hold": partial(cmd_land_hold, ports=ports),
        "land-next": partial(cmd_land_next, ports=ports),
        "wo-tag": partial(cmd_wo_tag, ports=ports),
        "feature-done": partial(cmd_feature_done, ports=ports),
        "finding": partial(cmd_finding, ports=ports),
        "findings": partial(cmd_findings, ports=ports),
        "findings-count": partial(cmd_findings_count, ports),
        "backfill-wos": partial(cmd_backfill_wos, ports),
        "tool-check": partial(retry_known_failure, cmd_tool_check, ports),
        "g7-check": partial(cmd_g7_check, ports),
        "finding-drop": partial(cmd_finding_drop, ports=ports),
        "finding-rekind": partial(rekind_finding, ports),
        "reviewed": partial(cmd_reviewed, ports=ports),
        "doc-fix": partial(cmd_doc_fix, ports=ports),
        "first-time": partial(cmd_first_time, ports=ports),
        "layers": partial(cmd_layers, ports=ports),
        "land-cancel": partial(cmd_land_cancel, ports=ports),
        "wo-retire": partial(cmd_wo_retire, ports=ports),
        "wo-hold": partial(cmd_wo_hold, ports=ports),
        "folder-remove": partial(native_errors, (FileError, ProcessError), cmd_folder_remove, ports),
        "folder-widen": partial(cmd_folder_widen, ports),
        "zone-moves": partial(cmd_zone_moves, ports),
        DRAIN_CHECK: partial(cmd_drain_check, ports),
        "set": partial(cmd_set, ports),
        "join": partial(proof_command, partial(native_errors, (FileError, ProcessError),
                                               partial(retry_known_failure, cmd_join)), ports),
        "zit": partial(proof_command, partial(native_errors, (FileError, ProcessError), cmd_zit), ports),
        "zone-push": partial(proof_command, partial(native_errors, (FileError, ProcessError), cmd_zone_push), ports),
        "docs-close": partial(proof_command, partial(native_errors, (FileError, ProcessError), cmd_docs_close), ports),
        "squash": partial(cmd_squash, ports),
        "squash-withdraw": partial(cmd_squash_withdraw, ports),
        "show": partial(cmd_show, ports),
        "approve": partial(cmd_approve, ports),
        "fix-folder": partial(cmd_fix_folder, ports),
        "fold": partial(cmd_fold, ports),
        "send-back": partial(cmd_send_back, ports),
        "sent-back-drop": partial(cmd_sent_back_drop, ports),
        "would-merge": partial(cmd_would_merge, ports),
        "land-change": partial(cmd_land_change, ports),
        "land-verdict": partial(proof_command, cmd_land_verdict, ports),
        "g7-run": partial(proof_command, cmd_g7_run, ports),
        "reach-answer": partial(cmd_reach_answer, ports),
        "back-out": partial(cmd_back_out, ports),
        "revert": partial(cmd_revert, ports=ports),
        "install-hook": partial(cmd_install_hook, ports),
        "ensure-ccwuji": partial(native_errors, (FileError, ProcessError), cmd_ensure_ccwuji, ports),
        "accept-positions": partial(cmd_accept_positions, ports),
        "file-fix-forwards": partial(cmd_file_fix_forwards, ports),
        "keep-sync": partial(cmd_keep_sync, ports),
        "docs-next": partial(cmd_docs_next, ports),
        "docs-done": partial(cmd_docs_done, ports),
        "docs-review-count": partial(cmd_docs_review_count, ports),
        "docs-land": partial(cmd_docs_land, ports),
        "alpha-install": partial(native_errors, (ProcessError, TextError), cmd_alpha_install, ports),
        "alpha-bisect": partial(proof_command, partial(native_errors, (ProcessError, TextError), cmd_alpha_bisect), ports),
        "host-reserve": partial(native_errors, (ProcessError, TextError), cmd_host_reserve, ports),
        "host-release": partial(native_errors, (ProcessError, TextError), cmd_host_release, ports),
        "validate-run": partial(proof_command, partial(native_errors, (ProcessError, TextError), cmd_validate_run), ports),
        "promote": partial(proof_command, partial(native_errors, (ProcessError, TextError), cmd_promote), ports),
        "migrate": partial(proof_command, cmd_migrate, ports),
        "service": partial(cmd_service, ports),
        "validate-suite": partial(cmd_validate_suite, ports=ports),
    }
