"""land_v55: the [land] v55 functions of bin/codeteam-land, one public function per file named after it.

Host rule: every file that calls into bin/codeteam-land annotates a module global `host`, and its function writes
each name of bin/codeteam-land's namespace (functions, classes, constants, imported modules) as `host.<name>`;
annotations are the exception: they are never evaluated (from __future__ import annotations) and keep bare names. bind
sets each file's `host` before the file runs, to an object that reads the namespace it is handed at call time, so a
patch on the script reaches these functions, and two loads of the script never share one. code_read_docs.py and
doc_fix_crew_refusal.py read no host. land_files.py (CONSTANTS) holds no function and reads no host: it names the
[land] v55 files, and bind hands its names to the script with the functions.

Folders. Every jj call goes through share/codeteam_jj.py with the team's config file, written first, so jj never reads
or writes a user's own config (S-4 in team/settled.md; SPEC v5.5 §11; R-27: never `jj config set`). The jj-config
command writes that file and prints its path, with no jj call. The tool's internal cuts (revert, docs stamps,
migration) stay git worktrees through wo_cut_git, landed by the git landing; the seat commands below (join, zit,
squash, squash-withdraw, show, approve, send-back, would-merge) do the request's and the zone's steps in jj, and
land-change and land-verdict land, publish and move the zones in jj.

Seat commands. The request lead joins (SPEC v5.5 §5.2-5.3); the zone coordinator runs the zone's ZITs (§6; a run
over the slow-tests limit is flagged, never held, with a follow-up for the zone's next squash: zit_slow_tests),
squashes (§7.1) and withdraws a squash still out, with its reason (squash-withdraw); Kong reads, approves and trial-merges a
squash, or sends its findings back to the zone (§7.3-7.4); he cuts his fix folder with fix-folder, at the
change's current commit, holding the paths of the zone whose squash it is. An approval holds at a later commit of the change while
its diff is unchanged since (settled S-3) or, for one recorded with approve --with-fix (before the fold, at the commit
Kong reviewed, while his fix is its own change), while the interdiff from that commit is exactly the recorded fix
(kept_approval, over approval_record; land-change, approve and a zone move's keep_moved_approval, which
report_moved_zone calls, keep it this way); land-change holds the change until the fix is folded; anything else voids
it. Each command writes the team's jj config first (S-4) and gives its path to the library's jj calls (zit_lock takes
none). The library keys a zone's ZIT lock and its
S-2 squash record by the zone string it is given, so zit, squash and squash-withdraw, which name a zone, give it as its
bookmark zone/<zone>, as wo-cut records it; land-change keys
the ZIT lock and squash out of the zone it finds from the change the same way, join passes the bookmark wo-cut
recorded, and the zone moves after a publish use zone/<zone>.
The findings command, which is not a seat command, also lists the findings sent back and not approved since
(sent_back_open, over the rounds sent_back_records reads from each record sent_back_record parses).

Landing. land-change lands an approved squash on integration in the team's integration folder (SPEC v5.5 §8.1, G6) and
lists what it changed for Nagatha's checks, with the G7 commands (g7_commands, R-39): the check slot's steps for the
zones it reaches first (check_slot_steps, which compile_steps shares; S-54), then the integration tests; when integration's
recorded position is behind base's (a refused publish, then origin moved again), land-change first puts integration on
base. A comment-only squash (comment_only_squash, §8 step 5) is published by land-change at once, without G7; every
other landing waits in LANDING_FILE for land-verdict, which takes her verdict (§8.3, G7) after flagging a G7 run over
the slow-tests limit (g7_slow_tests, S-37): fail puts integration back on base, pass publishes the base (§8.4, G8). A
publish tells the zones it reaches and moves every zone with a folder onto it (§9). land-change with no change, or
--all, lands a batch (§8): every approved squash out in approval order (batch_queue), each landed by land_batch, the
landed ones waiting for one verdict (wait_for_verdict; a waiting record lists its members, landing_members). A batch
fail (fail_batch) puts integration back on base (reset_batch), sends each failing member (failing_members) back to its
zone, and lands the rest again and publishes them at once, with no second G7. A failure in a zone with no squash in
the batch goes to the members whose changed lines lie on the failing test's path (unowned_failure, the one place of
Bob's V55-BATCH-1 rule, over function_ranges, failing_test_callees and squash_hunks), or, when none does, is fixed forward in
the zone that owns the failing test; a batch pass moves base once and publishes each member (publish_batch). One landing or batch waits at a time, and both
commands hold the queue's lock. A zone's squash out is the library's squash_out, asked in the zone's folder; the zone that
holds a change's squash is zone_for_squash's, which land-change, the batch landing, send-back and fix-folder share;
land-change also holds the zone's ZIT lock while it lands.

Orc is a zone here too (SPEC v5.5 §2): its folder zwt/orc holds the whole repository, and the mail a zone's
coordinator gets (a conflicted or failed landing, conflicts after a move) goes to the orchestrator; a squash that
changed in a move goes to Kong unless its approval is kept (kept_approval), as for any zone. Under [land] v55 the git landing refuses an orc work order a person
cut; orc's work lands as zone orc.

Guarded positions. jj runs no git hooks, so the reference-transaction hook cannot stop a jj move of integration or
base (S-1). Under [land] v55 the rule is that only this tool moves them, but jj still can: each move this tool makes is
recorded, and every landing first checks that the guarded refs are still where the record says, so a move by anything
else is caught at the next landing and stops the queue.

Review after publish (§9 step 6, R-36). A publish closes the open findings its squash named with squash --fixes and
the slow-tests follow-ups it named the same way (record_fixes keeps them in FIXES_FILE by change ID, close_fixes
closes them; a publish also retries the leftover entries of earlier published changes; squash-withdraw drops the
entry, drop_fixes) and asks the reviewers after publish (owners) to read the change (ask_review); nothing waits for
them. Under [land] v55 finding, findings, reviewed and layers --change name a published change by its ID or a unique
prefix (published_change): change_finding files a finding on it and sends the fix to the zone's coordinator for the
zone's next squash (a security finding through security_fix_forward, which also tells the orchestrator when it is not
the coordinator: rule 12), change_reviewed records a review in REVIEWED_FILE, and change_layer_changes lists the layer
violations the change added, with the [layers] order from the team manifest at each commit (manifest_at; the disk
copy for both when the manifest is outside the repo; a commit without the manifest, in the repo, has no order).
record_tool_findings records the check slot's tm findings (by Temperare) in the findings files, a security finding open
and raised through security_fix_forward, any other error finding refused, a rule that covers nothing open as a
rule-file row, so findings-count counts them with the reviewers'. The
tool-check command (cmd_tool_check), the command a team's ZONE_CHECK_CMD can call for the check slot, runs tm at the
git top (tm_check_run) and hands a report of exit 1, 4 or 6 to record_tool_findings under tool_check_key's key. The
findings command's listing helpers (findings_key, filtered_findings, print_findings, finding_line) serve v5.4 and v5.5
alike: bind runs for every team, and findings_key resolves a published change only under [land] v55. findings-count
(cmd_findings_count, finding_counts) counts every finding and sent-back round by kind, Reason: and raiser, under
either, and writes nothing.

Bisect (§10.4). When the base's tip fails validation with tests no open finding holds and squashes published since
the last pass went untested, bisect_blame searches them with validation runs logged to BISECT_FILE and names the zone
the new findings go to.

Validation load failures (SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311; v5.4 and v5.5 alike): validate_one sorts a
failed run's tests (sort_failures) by history (load_history, changed_since, touches_test) and one rerun alone
(rerun_alone) into load failures, logged with the load average (load_average) to LOAD_FAILURES_FILE (load_log_rows,
append_load_log) and never filed, the third asking the test's zone once for a fix (load_fix_request), and real ones,
filed as before, while a commit with no product or validation-test change since the last pass gets a skip row instead
of a run (unchanged_since_pass, skip_validation).

The session/ subfolder holds bin/codeteam's session functions, bound by bin/codeteam with its own bind, not by this one.
"""
import importlib.util
from pathlib import Path
from types import ModuleType

FILES = (
    # folders
    "jj_config", "cmd_jj_config", "ensure_jj_repo", "lane_deps", "zone_folder_paths", "ensure_zone_folder",
    "wo_cut_folder", "refuse_request_folder", "in_sparse", "cmd_folder_remove", "uncommitted", "retire_request",
    # seat commands
    "require_v55", "jj_failures", "existing_zone_folder", "cmd_join", "cmd_zit", "zit_passes", "zit_log_lines", "zit_slow_tests", "slow_squash_request",
    "remove_joined",
    "cmd_squash", "cmd_squash_withdraw", "jj_withdraw", "waiting_landing", "save_withdrawal", "drop_squash_review",
    "approved_commit", "save_approval", "cmd_show", "cmd_fix_folder", "cmd_approve", "rerecord_approval", "cmd_send_back",
    "sent_back_commit", "sent_back_record", "sent_back_records", "sent_back_open", "cmd_would_merge",
    # landing
    "integration_folder", "zone_squash", "try_exclusive", "code_read_docs", "doc_fix_crew_docs", "doc_fix_crew_refusal",
    "comment_only_squash", "cmd_land_change",
    "land_under_zit_lock", "integration_onto_base", "check_landing_approval", "refuse_conflicted_landing", "landing_list", "landing_blast",
    "check_slot_steps", "g7_commands", "g7_slow_tests",
    "landing_members", "batch_queue", "land_batch", "wait_for_verdict",
    "cmd_land_verdict",
    "reset_batch", "fail_batch", "failing_members", "unowned_failure", "function_ranges", "failing_test_callees",
    "squash_hunks", "publish_batch",
    "reset_landing", "fail_landing", "publish_landing", "move_zones_onto", "report_moved_zone", "keep_moved_approval",
    "retry_zone_moves",
    "v55_zones", "zone_for_squash", "zone_coordinator", "v54_orc_refusal",
    # review after publish (§9 step 6)
    "published_change", "record_fixes", "close_fixes", "drop_fixes", "ask_review", "change_finding", "change_reviewed",
    "change_layer_changes", "manifest_at", "security_fix_forward", "record_tool_findings",
    # the --fixes ids land and wo-tag take
    "check_fix_ids",
    # the check slot's tool check (S-54, S-55)
    "cmd_tool_check", "tm_check_run", "tool_check_key",
    # findings listing (v5.4 and v5.5)
    "findings_key", "filtered_findings", "print_findings", "finding_line", "finding_counts", "cmd_findings_count",
    # guarded positions (S-1), and keep-sync, which moves none of them
    "v55_refs", "current_positions", "recorded_positions", "record_positions", "positions_hold",
    "cmd_accept_positions", "cmd_keep_sync",
    # §10 bisect
    "published_rows", "published_zone", "open_validation_tests", "failing_names", "bisect_step", "bisect_published",
    "bisect_blame", "bisect_answer",
    # the CodeGraph root a range read uses (V55-BATCH-1)
    "index_root",
    # folder index seed (S-59)
    "seed_folder",
    # findings store
    "append_findings",
    # the approval and its recorded fix (S-3, S-64)
    "approval_record", "kept_approval", "save_kept_approval",
    # request folder widened on use
    "widen_request_folder", "cmd_folder_widen",
    # the docs stamp's name (v5.4 and v5.5)
    "stamp_name",
    # migrate's reland work order name
    "reland_name",
    # validation load failures (SPEC v5.5 Stage 7 steps 1, 4, 5)
    "load_history", "changed_since", "touches_test", "rerun_alone", "load_average", "load_log_rows", "append_load_log",
    "load_fix_request", "sort_failures", "unchanged_since_pass", "skip_validation",
)
# The file of names, not functions: the [land] v55 files in the team's land/ folder and the integration folder.
CONSTANTS = "land_files"


class _Host:
    """bin/codeteam-land's namespace as attributes, read at each access."""

    def __init__(self, namespace: dict) -> None:
        self._namespace = namespace

    def __getattr__(self, name: str) -> object:
        try:
            return self._namespace[name]
        except KeyError:
            raise AttributeError(name) from None


def bind(namespace: dict) -> dict:
    """Run each file as a fresh module whose host reads namespace, and CONSTANTS as a fresh module with no host; return
    {name: its function} for FILES and {NAME: value} for CONSTANTS' upper-case names."""
    host = _Host(namespace)
    bound = {}
    for name in FILES:
        module = _fresh(name)
        # Set before the file runs: its @host.contextmanager decorators read host then.
        module.host = host
        module.__spec__.loader.exec_module(module)
        bound[name] = getattr(module, name)
    names = _fresh(CONSTANTS)
    names.__spec__.loader.exec_module(names)
    bound.update({key: value for key, value in vars(names).items() if key.isupper()})
    return bound


def _fresh(name: str) -> ModuleType:
    """A new, unrun module for <this folder>/<name>.py, not registered in sys.modules."""
    spec = importlib.util.spec_from_file_location(f"land_v55.{name}", Path(__file__).resolve().parent / f"{name}.py")
    return importlib.util.module_from_spec(spec)
