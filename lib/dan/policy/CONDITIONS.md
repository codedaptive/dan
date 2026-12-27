- Agent tool declarations preserve the allowed agent names — v2/tests/test_allowed_agents.py::test_allowed_agents
- Missing agents trigger bounded retries and a final alert — v2/tests/test_agent_check_action.py::test_agent_check_action
- Only an interrupted resume with its exit resolved is cancelled — v2/tests/test_resume_cancelled.py::test_resume_cancelled
- Resume turns match the team, seat and start and expire after sixty seconds — v2/tests/test_check_agents_resume.py::test_check_agents_resume_one_at_a_time
- A start waits for the newest unobserved start within the stagger interval — v2/tests/test_start_held.py::test_start_held
- Resume choice respects both saved state and launch configuration — v2/tests/test_start_resumes.py::test_start_resumes
- A first turn is measured against the same terminal and its initial count — v2/tests/test_turn_since_start.py::test_turn_since_start
- Staff starts respect presence, mail and pending starts — v2/tests/test_staff_starts.py::test_staff_starts
- A starving lane is selected from the eligible waiters — v2/tests/test_starving_lane.py::test_starving_lane
- The lane session is the current transcript or the empty string — v2/tests/test_lane_lines.py::test_lane_states_receives_lane_session
- Waiting rows stay out of lead and parked counts on every team — v2/tests/test_lane_lines.py::test_lane_lines_skips_nonlanding_waits
- Landing names come from the matching command and its set arguments — v2/tests/test_stalled.py::test_landing_work_order_names
- Work is measured from the selected base or v5.5 bookmark — v2/tests/test_own_since.py::test_own_since
- A named wait reports only a quiet target with supporting evidence — v2/tests/test_stalled_waits.py::test_stalled_named_waits
- Delivered requests with subsequent work or replies are suppressed — v2/tests/test_patrol_unanswered_requests.py::UnansweredRequestsTest::test_unanswered_requests
- Review requests advance only at the configured repeat ages — v2/tests/test_patrol_review_requests.py::test_patrol_review_requests
- Low disk warnings rearm only after sustained recovery — v2/tests/test_disk_watch.py::test_disk_warning_cases
- The disk alarm converts GiB to GB (GiB × 2^30 / 1e9) and counts exactly 100 GB as not under — v2/tests/test_scheduler_disk_alarm.py::test_disk_alarm
- A lane uses only the selected transcript to classify its leads and parks a dead lead without a tree after a day — lib/dan/contracts/test_patrol.py::test_lane_states_follow_transcript
- Stage words and awaited tokens exclude waiting rows before lead lookup — tests/runtime/integration/test_lane_row_waits.py::test_lane_states_non_landing_waits
- The session and patrol read the same ledger rows, tree tokens and lead IDs — tests/runtime/integration/test_lane_work_helper_states.py::test_lane_work_helper_states; a stage-only row (`<wo> · lead <id> (<date>) · <tree>`) gives `agent-<id>` through the one shared reader, parse_rows then stage_lead_tokens, which both patrol and runtime's ledger read (twpwktuu#3; pmqszzoq) — tests/runtime/integration/test_lane_row_waits.py::test_lane_states_stage_lead; without an `agent-` tree token or an existing resolved tree, including when a named tree is gone, a stage-only lead counts in the ledger only when found; if no leads remain, an order under a day old stays active and an older or unknown-age order is parked — tests/runtime/integration/test_lane_row_waits.py::test_lane_states_stage_lead
- Patrol also takes a row's lead id from the start of its stage (`lead <id>`) — v2/tests/test_patrol_stage_lead_tokens.py::test_stage_lead_tokens
- A row with no `agent-` tree token and no tree that exists (`dan.policy.stage_only_row`) gets a line only when its lead is found, whether or not v1 lists it; a listed active one still counts running — v2/tests/test_quiet_judges_lanes.py::test_lane_lines
- One found-only predicate: a row whose tree field holds no `agent-` token and whose tree does not exist (the caller checks the file system and passes tree_exists) is stage-only — v2/tests/test_stage_only_row.py::test_stage_only_row
- Given each transcript's (size, mtime_ns) and the signatures last seen, changed_transcripts names only the transcripts that are new or changed — v2/tests/test_changed_transcripts.py::test_changed_transcripts
- ReadBudget holds a tick's transcript read allowance: take, grant, require, defer, fail and read_ok, and judgment; one read a tick may go over, and a judgment that defers part way keeps the tails it paid for — v2/tests/test_scheduler_read_budget.py::test_dead_helpers_budget_carries_child_reads, v2/tests/test_patrol_round_budget.py::test_findings_carries_lead_states_across_budget_resets

## Scheduler

- Only non-ride messages count as real mail, in input order — v2/tests/test_store_store.py::StoreTests::test_real_mail
