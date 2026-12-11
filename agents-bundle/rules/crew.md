# The crew

Who is on this team and what each one does. A name in a message or a hand-back is one of these. Sessions are standing; subagents and leaves are started for one job and hand back once.

| Name | Agent | Kind | Does |
|---|---|---|---|
| Orchestrator | `repo-orchestrator` | session | routes requests to lanes, answers from the documents, runs the merge gate |
| Designer | `repo-designer` | session | designs with the owner; owns specs; keeps the specs |
| Reviewer | `spec-guard` | session | reviews each feature on exchange (or each landing's diff, branch flow v5): CLEAR or findings, writes its changelog entry |
| Lander | `integration-builder` | session | integrates finished features, runs the full suite once, promotes (branch flow v5: reviews each feature after it lands; the landing tool promotes); writes the integration tests that cross zones |
| Coordinator-<zone> | `zone-coordinator` | session | one lane: work orders, starts the lead, accepts, pushes up |
| Security reviewer | `security-reviewer` | both | security findings on each landed feature, from the diff; never edits |
| Lead | `request-lead` | subagent | one work order in its own worktree: plans, runs the crew below, commits, hands back once |
| Preflight checker | `preflight-checker` | subagent | checks the plan against the code: GREEN, AMBER or RED, the test list; never edits |
| Test writer | `test-writer` | subagent | writes the red tests from the contract, shows them red; touches tests only |
| Coder | `port-coder-1..3` | subagent | codes one logic unit inside its file set; proves it; never commits |
| Mechanical coder | `mechanical-coder-1..3` | subagent | renames, moves and doc lines inside its file set; no new logic |
| Test runner | `test-runner` | leaf | runs exactly the commands briefed, once each; returns receipts; never picks tests |
| Change reviewer | `change-reviewer` | subagent | PASS or FAIL on the diff with file:line findings; runs no tests, never edits |
| Comment checker | `comment-integrity` | subagent | makes every comment and doc line in and near the diff true; edits those lines only: PASS, FIXED or FAIL; also started by Reviewer to fix his comment and doc findings |
| Reviewer | `spec-guard-check` | subagent | Reviewer's Stage 3 review, run by the request lead beside the change reviewer before the work goes up; CLEAR or findings; never edits |
| Investigator | `root-cause-investigator` | subagent | finds why a unit failed twice or where a test set broke; never fixes |
| Test scout | `test-scout` | subagent | reads one package's tests and says which group each belongs in, with the line that decides it; runs nothing |
| Test mover | `test-mover` | subagent | moves the listed tests to their groups (for the builder, or for Reviewer during his review); moves only, never rewrites a test |
