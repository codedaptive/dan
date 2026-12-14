"""land_v55: the [land] v55 functions of bin/codeteam-land, one public function per file named after it.

Host rule: every file that calls into bin/codeteam-land annotates a module global `host`, and its function writes
each name of bin/codeteam-land's namespace (functions, classes, constants, imported modules) as `host.<name>`;
annotations are the exception: they are never evaluated (from __future__ import annotations) and keep bare names. bind
sets each file's `host` before the file runs, to an object that reads the namespace it is handed at call time, so a
patch on the script reaches these functions, and two loads of the script never share one. code_read_docs.py,
doc_fix_crew_refusal.py, failing_entries.py, held_receipts_file.py, in_cover.py, is_module_name.py, lane_jin_toml.py, note_move.py, own_check_ids.py, owned_glob_matches.py, print_tool_findings.py,
receipt_files.py, receipt_path.py, receipts_file_set.py, replay_receipts.py, runs_ccjin.py, send_move_note.py, spec_doc.py, split_landed.py, without_positions.py and zone_folders.py read no host; zone_folders.py is for bin/codeteam's side, loaded by path, so it is not in FILES.
land_files.py (CONSTANTS) holds no function and reads no host: it names the [land] v55 files, the integration folder,
the drain-check verb (DRAIN_CHECK) and the results of a run that did not finish (UNFINISHED), and bind hands its
names to the script with the functions.

The prose on folders, seat commands, landing, orc, guarded positions, review after publish, bisect, the
validation finding owner and validation load failures is in README.md beside this file. core/ holds bin/codeteam-land's own sections, run in
its namespace by core's load.

The session/ subfolder holds bin/codeteam's session functions, bound by bin/codeteam with its own bind, not by this one.
"""
import importlib.util
from pathlib import Path
from types import ModuleType

FILES = (
    # folders
    "ensure_ccwuji_repo", "cmd_ensure_ccwuji", "lane_deps", "zone_folder_paths", "cover_paths", "lane_jin_toml", "folder_lock_path",
    "ccwuji_folder_retry", "ensure_zone_folder", "widen_zone_folder",
    "wo_cut_folder", "clone_build_output", "refuse_request_folder", "cmd_folder_remove", "save_unsaved_diff", "uncommitted",
    "retire_request", "retired_folder_record", "gone_workspace", "retire_gone_workspace", "own_work_tree", "live_cwd_pid", "remove_request_tree",
    "review_fails", "carry_review_fails",
    "require_v55", "integration_builder", "require_seat", "jj_failures", "existing_zone_folder", "cmd_join", "ccjin_unit_status", "g1_stands", "rebase_touch", "require_tool_check", "carry_tool_check", "pass_stands", "carry_receipts", "runs_ccjin", "cmd_zit", "standing_zit_pass", "plain_zit_run",
    "ccjin_zit", "receipt_files", "receipt_path",
    "receipts_file_set", "replay_receipts", "owned_glob_matches", "zit_passes", "root_file_paths", "missing_root_files", "zone_zit_steps", "zit_log_lines", "zit_slow_tests", "slow_squash_request",
    "remove_joined", "zone_boundary",
    # G6 and G8 records, the approval's READY, the finding's receipt
    "ccjin_proven", "integration_proven", "add_evidence", "record_publish_evidence", "wuji_published", "ready_to_builder", "finding_receipt",
    # ccjin levels, G7 receipts, the held receipts and the set's G4 record
    "ccjin_run_args", "own_checks_scope", "nested_zone_folders", "zone_test_files", "zone_integration_tests", "tree_files", "own_check_ids", "ccjin_has_checks", "zone_check_ids", "ccjin_units_proven","ccjin_g7_steps", "in_cover", "cover_members", "ccjin_answer", "fresh_failed_receipts", "rerun_flaky", "g7_test_failures", "failing_entries", "rerun_g7_steps", "base_run", "off_path_failure", "off_path_no_new_failure", "recommit_g7_receipts", "off_path_fix_forward", "owe_failures", "file_placeless","commit_receipts", "commit_g7_receipts", "held_receipts_file", "held_receipts", "hold_receipts", "drop_taken_receipts",
    "zone_took_request", "not_joined", "join_base", "wuji_base", "own_zone_work", "open_request", "set_partners",
    "ensure_zone_branch", "cut_partners", "partner_side", "partner_merge_conflicts",
    "zone_set", "end_set", "release_set_folders", "cmd_set", "request_partners", "wuji_partner",
    "landing_set", "set_left_out", "set_live_records",
    "cmd_squash", "exit_on_paused", "with_doc_levels", "member_descriptions", "squash_paths", "cmd_squash_withdraw", "waiting_landing", "save_withdrawal", "drop_squash_review",
    "approved_commit", "save_approval", "drop_approval", "mark_approval_published", "cmd_show", "cmd_fix_folder", "cmd_fold", "cmd_approve", "rerecord_approval", "commit_on_base", "cmd_send_back",
    "sent_back_commit", "sent_back_record", "sent_back_records", "sent_back_open", "cmd_sent_back_drop", "cmd_would_merge",
    "integration_folder", "zone_squash", "zone_squash_commit", "zone_at_commit", "try_exclusive", "code_read_docs", "doc_fix_crew_docs", "doc_fix_crew_refusal",
    "comment_only_squash", "cmd_land_change", "squash_member_subjects", "docs_seat_squash", "carry_squash_approval",
    "crosses_zones", "landing_when",
    "cargo_lock_resolution", "land_on_lock_regen",
    "land_under_zit_lock", "clean_integration_folder", "integration_onto_base", "check_landing_approval", "made_after_approval", "standing_approval", "refuse_conflicted_landing", "landing_list", "landing_blast",
    "check_slot_command", "check_slot_steps", "g7_check_step", "cmd_g7_check", "g7_commands", "code_read_view", "g7_steps", "g7_owner_zones", "record_row", "g7_slow_tests",
    "landing_members", "drain_items", "cmd_drain_check", "squash_holds", "unknown_revision", "hold_target", "save_hold", "hold_squash", "release_squash", "hold_stamp", "held_squash_rows", "batch_queue", "split_landed", "land_batch", "add_to_landed", "wait_for_verdict",
    "cmd_land_verdict", "cmd_g7_run", "cmd_back_out",
    "unapproved_members", "reland_rest", "reset_batch", "fail_batch", "failing_members", "unowned_failure", "g7_fix_forward", "placed_failures", "missing_name", "removed_name_members",
    "function_ranges", "failing_test_callees", "squash_hunks", "publish_batch", "pack_refs",
    "set_published", "record_g7_tested", "append_published_row", "save_unfinished_members",
    "reset_landing", "reset_onto", "fail_landing", "publish_landing", "queue_zone_moves", "close_published_fixes", "commit_header", "squash_wos", "cmd_backfill_wos", "published_row", "move_zones_onto", "refresh_moved_zone", "squash_commit", "refused_key", "backed_off", "move_published_zones", "moves_after_lock",
    "folderless_failures", "zone_movers", "zone_branch_exists", "zone_at_base", "file_lock", "landing_hold_lock", "held_zones", "hold_checked", "save_moves_record", "approvals_lock", "rerecord_if_approved", "report_moved_zone", "paused_replay", "paused_move", "keep_moved_approval", "recheck_moved_approval", "ask_moved_review", "retry_gates_open", "retry_zone_moves", "moves_record", "unmoved_published", "zone_holds_published", "mark_published_moves", "note_move", "send_move_note",
    "v55_zones", "zone_for_squash", "zone_coordinator", "v54_orc_refusal",
    # review after publish (§9 step 6)
    "published_change", "record_fixes", "carry_fixes", "close_fixes", "drop_fixes", "ask_review", "route_finding", "rekind_finding", "change_finding", "change_reviewed",
    "change_layer_changes", "manifest_at", "security_fix_forward", "record_tool_findings", "fix_batch",
    "daily_fix_forward", "docs_fix_forward", "spec_doc",
    # the --fixes ids land and wo-tag take
    "check_fix_ids",
    "cmd_tool_check", "tool_check", "record_tool_check", "append_tool_check",
    "own_commit_files", "own_diff_hash", "paths_cover_own_diff", "git_stdout",
    "print_tool_findings", "cctao_check_run", "check_command_run", "tool_check_key", "tool_check_base", "json_or_none", "report_at_top",
    # findings listing (v5.4 and v5.5)
    "findings_key", "filtered_findings", "print_findings", "finding_line", "finding_counts", "aware_time", "cmd_findings_count",
    # guarded positions (S-1), and keep-sync, which moves none of them
    "v55_refs", "current_positions", "recorded_positions", "record_positions", "positions_hold",
    "cmd_accept_positions", "accepted_publications", "cmd_keep_sync",
    # §10 bisect
    "published_rows", "published_zone", "open_validation_tests", "failing_names", "bisect_probe", "bisect_base",
    "bisect_step", "bisect_published", "bisect_blame", "bisect_answer",
    # validation finding owner, G7 failure owner, fix-forward owner
    "path_owner", "specific_owner", "fix_forward_owner", "path_test_owner", "mapped_test_owner", "is_module_name",
    # the CodeGraph root a range read uses (V55-BATCH-1)
    "index_root",
    # the [land.contracts] consumers a set of paths reaches (spec v5 §4)
    "contract_consumers",
    # folder index seed (S-59)
    "seed_folder",
    # findings store
    "append_findings",
    # the approval and its recorded fix (S-3, S-64)
    "approval_files", "zone_approvals", "approval_record", "unkept_approval", "kept_approval", "without_positions", "save_kept_approval", "fix_record",
    # request folder widened on use
    "widen_request_folder", "request_folder_target", "generated_targets", "cmd_folder_widen",
    # the docs stamp's name (v5.4 and v5.5)
    "stamp_name",
    # migrate's reland work order name
    "reland_name",
    # the runners' stdout, line-buffered for launchd's log file
    "line_buffered_stdout",
    # validation load failures (SPEC v5.5 Stage 7 steps 1, 4, 5)
    "load_history", "changed_since", "touches_test", "rerun_alone", "load_average", "load_log_rows", "append_load_log",
    "load_fix_request", "sort_failures", "unchanged_since_pass", "skip_validation",
    "docs_queue_module", "squash_source", "docs_seat_commit", "queue_docs_job", "docs_hold", "cmd_docs_next",
    "cmd_docs_done", "cmd_docs_review_count", "request_squash_ref", "cmd_docs_land",
)
# The file of names, not functions: the [land] v55 files in the team's land/ folder and the integration folder.
CONSTANTS = "land_files"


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


# Loaded by path: this module is loaded without submodule_search_locations, so a relative import fails.
_host_module = _fresh("namespace_host")
_host_module.__spec__.loader.exec_module(_host_module)
_Host = _host_module._Host
