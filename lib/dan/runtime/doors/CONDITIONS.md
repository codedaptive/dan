# Branch operations

- Push-up checks each applicable wall with its original arguments — tests/runtime/test_walls_refusals.py::test_share_module_verdicts_and_wall_arguments
- A push-up squash lists only the original subjects — tests/runtime/test_v55_branches.py::test_push_up_squash_body_lists_only_original_subjects
- Concurrent sweep requests cause one more pass before the lock is released — tests/runtime/integration/test_v55_maintenance.py::test_accepted_sweep_repeats_once_when_another_request_arrives
- A push needs a passing record for this tree — tests/runtime/test_v55_branches.py::test_push_requires_coverage_of_this_tree
- A promotion lists the included changes oldest first — tests/runtime/test_v55_branches.py::test_promote_preserves_short_ids_oldest_first
- Picks resolve to unique commits in file order — tests/runtime/integration/test_v55_workflow.py::test_picks_resolve_once_in_file_order
- READY messages must match the step, features and tip for every decider — tests/runtime/integration/test_v55_workflow.py::test_ready_needs_all_deciders_for_the_same_change
- Worktree removal protects unaccepted or dirty changes — tests/runtime/integration/test_v55_workflow.py::test_remove_worktree_preserves_unaccepted_work

# Decisions and milestone status

- A failed retire reads back the fact's timeline; the timeline showing the fact withdrawn or retired settles it, and the command exits 0 with the call's failure on stderr — tests/runtime/tests/unit/test_v55_decide_retire_readback.py::test_moot_file_retire_readback, tests/runtime/tests/unit/test_v55_decide_commands.py::test_commands_file_outcome
- A failed retire whose fact is still active, absent from the timeline, or whose timeline reply has null data, null meta or no facts fails with the call's kind and text and says whether the fact is still active or the outcome unknown; a retire that got no answer and still shows active is retried once, and a retry that settles reports its own outcome — tests/runtime/tests/unit/test_v55_decide_retire_readback.py::test_moot_file_retire_readback
- The milestone reader reads only the writer's form, newest first; a full page, null data, null meta or a timeout is a fault, never no status; meta.completeness is not read — tests/runtime/tests/unit/test_v55_decide_readers.py::test_moot_milestone_round_trip
