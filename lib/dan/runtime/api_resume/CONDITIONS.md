# Resume and maintenance

- Refresh invalidates the process directory cache until the next lookup — tests/runtime/integration/test_refresh_live_cwds.py::test_refresh_live_cwds_reloads_the_cached_process_listing
- A timed-out git read leaves a tree's activity unknown, so the tree is never taken for idle and a bounced request stays held — tests/runtime/integration/test_refresh_live_cwds.py::test_a_timed_out_git_read_reads_as_active_now
- A timed-out lsof keeps the tree — tests/runtime/integration/test_refresh_live_cwds.py::test_a_timed_out_lsof_keeps_the_tree
- A failed heads deletion still allows the backup deletion — tests/runtime/integration/test_delete_github_copies.py::test_heads_failure_still_attempts_backup
- Old temp entries are removed while locks and active trees survive — tests/runtime/integration/test_v55_maintenance.py::test_old_entries_go_and_fresh_ones_and_locks_stay
- An unmirrored branch makes branch audit exit one — tests/runtime/test_branch_audit_exit.py::test_branch_audit_behind_and_unmirrored_exits_one
- The cron lock excludes concurrent jobs until the holder closes it — tests/runtime/integration/test_v55_maintenance.py::test_cron_lock_excludes_other_jobs_until_closed
- An open unit or a unit without its standing lane tree survives the sweep — tests/runtime/integration/test_v55_maintenance.py::test_unit_sweep_protects_open_or_uncheckable_units
- A work order keeps its tree and any build in use — tests/runtime/integration/test_v55_maintenance.py::test_work_order_sweep_only_clears_idle_builds
- Compaction resumes only after a new transcript boundary — tests/runtime/integration/test_v55_ownership.py::test_compact_recovers_only_after_a_new_boundary
