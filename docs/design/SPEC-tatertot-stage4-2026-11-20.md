# Tatertot Stage 4: the mechanics (milestone codeteam-jj 9)

Designer-CodeteamJJ, 2026-11-20, for Bob's #7126. The items, and what each is done by, are objective tatertot's Stage 4
(`~/dev_docs/forge-design/12-OBJECTIVE-tatertot.md:65-74`); the reasons and the 2026-11-19 token numbers are in
`21-TO-CODETEAM-JJ-pstack-and-plugins.md`. Bob: "These need to be converted to instructions to the teams". The
objective leaves the mechanics to the designer; this file rules them. Each item is a mechanism in the harness: none
adds a rule or a paragraph to a role file, and where a brief or an ask needs a field, the field is named here.

## 4.1 A review or a landing starts with nothing earlier in context

**How:** a `/clear` sent by the loop, not a new session and not a compaction. A compaction keeps a summary of the
earlier reviews, which the done line forbids; a new session costs a restart and its launch for the same empty
context.

- The landing tool marks each message that asks Kong for a review of one squash (or one landing, under v5.4) and each
  that asks Nagatha to review a landing or to run an integration batch: the message record carries `fresh: true`.
  Nothing else is marked: a NOTE, a ruling, a question to Kong or Nagatha keeps today's delivery.
- Before it delivers a marked message, the loop waits until the session is idle with no background work running
  (the same test `codeteam2 sleep` uses), sends `/clear`, then delivers the marked message alone in its own prompt,
  never bundled with other mail. Mail queued behind it waits for the next turn.
- The marked message is the whole brief. Kong's ask names the squash, the commands to read it, and the command that
  prints his own earlier findings and verdict on that squash, `codeteam-land <m> findings <change> --by <session>`,
  so a re-review holds its own history and no other squash. Nagatha's ask names what is about to land
  (`codeteam-land <m> queue`) and the batch, and no earlier landing.
- **Built by this item:** today `findings <change>` prints every reviewer's findings on the change and no verdict
  (`bin/codeteam-land` `cmd_findings`). The order that marks the asks adds `--by <session>`: that session's
  findings on the change, open and closed, and before them its latest verdict on the change with the commit it was
  given, read from the records each flow already keeps. No new record is built.
  - **v5.5 (a squash):** the verdicts are Kong's approval and send-back records. The latest is the approval when
    `approvals/<change_id>.json` exists (pass, at its `commit_id`; a send-back removes it), else the send-back in
    `sent-back/<change_id>.json` (findings, at its `commit_id`). The send-back findings before publish live only
    there, so `--by` prints them: the record's top round and each round under `earlier`, oldest first, with their
    commit and time (`bin/land_v55/cmd_send_back.py`, `_earlier`). Findings filed on the change after it publishes
    are in `findings/<change_id>.json` (`change_finding.py`) and print by their `by`.
  - **v5.4 (a landing):** the verdict is the review record's `reviewers` map, which keeps one per reviewer and
    overwrites it (`bin/codeteam-land` `reviewers[reviewer] = ...`), so only the latest prints; earlier rounds'
    findings are kept in the findings file and print by their `by`.
- A `/clear` is neither a cold start nor a compaction (moot-memory, "Standing staff"): the session does not run the
  journal reading before the marked message. It still runs the decision check its review needs
  (`moot_fact_search` on what the squash touches).
- **Counting:** one metric and one cohort, before and after. The metric is raw `cache_read_input_tokens`, summed over
  the session's assistant calls (not the weighted tokens of `token_summary.py`, which the 21-TO note's 111.0 M is).
  The cohort is codeteam-jj's Kong and Nagatha sessions, where this is built first. Before: their transcripts of
  2026-11-19 (Kong's raw figure there is 226,582,892; Nagatha's is counted the same way), divided by the review and
  landing asks delivered to each that day. After: the first full day after the change promotes, the same sum
  divided the same way. The sum from one marked message to the next is a different attribution of that day's
  tokens, not the same number: calls before the day's first ask and an interval that runs past midnight fall
  differently, so the report may give it beside the day figure but compares day with day. Both numbers, per review and per
  landing, with the call counts, go in one report under the building lane's `ledger/reports/`, named in its
  hand-back.

## 4.2 The three-try limit of G2 is kept by the harness

**What is counted:** FAILs of change reviews of one unit in one request worktree, as the lead's role text counts
them ("third FAIL: stop and return the findings to the coordinator").

- **The unit is named in the brief, by the request lead.** The lead writes, as the first lines of each
  change-reviewer brief, `Unit: <name>`, and for a review after a join conflict or on a resumed request,
  `Review: join` or `Review: resume`. These are fields for the hook, not text for the reviewer; the request lead's
  agent text says to write them (catalog text, team codeteam's).
- **Before the call:** a PreToolUse hook on `Agent` with `subagent_type` `change-reviewer` reads the brief. No
  `Unit:` line: refused, saying the line it needs. A unit with three counted FAILs and no unused grant: refused,
  saying "third FAIL on <unit>: return the findings to the coordinator; `zone-tool grant <worktree> review <unit>
  --reason <why>` allows one more. A review after a join conflict or on a resumed request is not refused: add
  `Review: join` or `Review: resume` to the brief". A `Review: join` or `Review: resume` call is never refused. A
  join or resume review sent without its line is counted like any other review until the limit; at the limit the
  refusal names the line, and the same brief with it runs.
- **After the call:** a PostToolUse hook on the same calls reads the reviewer's return for its verdict (PASS or FAIL,
  review-verdicts) and appends `{unit, review, verdict, security, findings, time}` to the worktree's guard file, the
  one `zone-tool grant` writes (`review` is `counted`, `join` or `resume`). `findings` is each finding of a FAIL as
  the return gives it: its file:line, `Reason:`, `Kind:` when it has one, and its text; a security finding also
  carries its severity and its owner (the worktree's zone). A security finding is recorded under any verdict: a PASS
  that carries one keeps its verdict and still appends the finding. A return with no verdict is not counted (4.3 marks it).
- **A security finding is recorded, never counted, never refused** (objective tatertot, "What it must match" 6;
  rule 12). The reviewer marks a security finding with `Kind: security` and `Severity: 1|2|3` beside its `Reason:`
  line (review-verdicts text, team codeteam's, routed with the lead's lines). A FAIL whose findings are all
  `Kind: security` is recorded with `security: true` and does not add to the three; a FAIL with any other finding
  counts once.
- **The security raise to the orchestrator** is the landing tool's own finding route, and a security finding must
  outlive the request worktree whose guard file first holds it (the guard file is in the worktree's git-dir,
  `bin/zone-tool` `_guards_save`; on v5.5 the join removes the request folder as soon as it succeeds, long before
  the squash publishes: SPEC v5.5 Stage 2 step 4, Bob, 2026-11-23, creator #14925).
  - **v5.5: held, then filed at publish by the landing tool.** Before it removes a request folder, the join (and any
    other command that removes a request folder: a close, a withdraw, the cleanup of a folder whose lead ended
    without joining) appends each security finding in that
    folder's guard file to the zone's held record, `<land dir>/security-held/<zone>.jsonl` (`team.dir`), with its
    file:line, severity, owner (the zone), text and the work order it came from, and raises each to the
    orchestrator at once with one NOTE (severity, file:line, owner, work order): rule 12's raise does not wait for
    a publish that may never come. A request folder removed without being joined (`wo-retire`, `folder-remove`)
    raises the NOTE the same way but holds nothing, since nothing joins from it; where its code still lands
    another way (carried into a later order, or a v5.4 order already landed), that NOTE is the finding's record
    (rule 12; creator #20142, on Kong's Q2 via Orc #16455). When the zone's next squash
    publishes (`publish_landing`, beside `_close_fixes`), the landing tool files each held finding of that zone on
    the published change through `change_finding`'s security route: `findings/<change_id>.json`, then
    `security_fix_forward` (`bin/land_v55/security_fix_forward.py`), a fix-forward REQUEST to the zone's coordinator
    and a NOTE to the orchestrator when that coordinator is not the orchestrator; then it empties the held record.
    A finding that fails to file is one stderr line, stays held for the next publish, and the publish stands. No
    coordinator step: the zone's next squash is the one that carries the joined work.
  - **v5.4:** the coordinator files `codeteam-land <m> finding <landing> --kind security` from test-status while
    the worktree exists, and `notify_finding` sends it to the orchestrator at once as a fix-forward.
- **Join and resume reviews do not add to the three.** They review new lines (the join's resolution) or a new round
  (the zone's ZITs failed); counting them against the unit's own rework would stop a request for work it was never
  asked to redo. Their FAILs are recorded with their kind, so the count can be read. The hook knows a join or a
  resume only by its line: one sent without it is counted like any other review, and adding the line to a later
  review does not take that count back.
- **On the third FAIL** the PostToolUse hook tells the lead, in the tool result, that the unit is closed to further
  review and that its findings go to the coordinator; the guard file keeps the three FAILs' findings.
- **The coordinator reads them in `zone-tool test-status`.** Built by this item: today `test-status` prints the
  test records only (`bin/zone-tool` `cmd_test_status`), though `cmd_grant`'s docstring says it prints the grants.
  The order that adds the review grant makes `test-status` print, per unit, the counted FAILs with their findings,
  the join, resume and security FAILs with theirs (a security one with its severity and owner), and the grants given
  and spent with who and why, and makes the docstring true.
- **The coordinator's grant** is `zone-tool grant <worktree> review <unit> --reason <why>`: one more review, logged
  with who and why, as for whole test runs.
- **What spends a grant:** the PreToolUse hook, when it lets a counted review of a unit past its limit. It adds one
  to the unit's spent count in the guard file, beside the grant count, as a whole run past its limit is counted
  today (`guard_run`, the guard file's `whole` map), and logs `{time, key: "review <unit>", spent: true}`. A grant
  is unused while the unit's grants exceed its spends. A join, resume or under-limit review spends none.
- **Proof:** a push-up on a throwaway team in which one unit gets three FAILs and the fourth review is refused; a
  grant allows exactly one more and the next is refused again; after the third FAIL, with no grant, a
  `Review: join` call runs and a `Review: resume` call runs; a FAIL with only `Kind: security` findings does not
  add to the three. The proof quotes `zone-tool test-status` three times: after a join FAIL (shown uncounted, with
  its findings), after a security FAIL (shown uncounted, with its findings, severity and owner), and after a grant
  is given and spent (shown with who, why and the spend). On v5.5 it also shows the security finding in
  `security-held/<zone>.jsonl` after the join removes the request folder, then filed on the published change
  (`findings <change>`) with the coordinator's REQUEST and the held record empty.

## 4.3 A subagent's return is checked for its fields

**First, the count.** Over the seven days before the order starts, every subagent transcript of the teams on this
machine (`~/.claude/projects/*/<session>/subagents/**/*.jsonl`): the last assistant text of each, checked for the
fields its agent hands back. The fields, for the count:

| Agent | Its return must hold |
|---|---|
| `test-runner` | per command briefed: the command, PASS or FAIL, the counts and the receipt path (`test-runner.md`) |
| `change-reviewer` | `PASS` or `FAIL` |
| `preflight-checker` | `GREEN`, `AMBER` or `RED` |
| `comment-integrity` | `PASS`, `FIXED` or `FAIL` |
| `spec-guard-check` | `CLEAR` or findings |
| `request-lead` | the commit, or the reason it has none |

The lane takes the exact shape from each agent's own file and says where a file names a different one; where they
differ, the agent file governs, since it is what the agent was told to return (the first count, cli's
tt4-return-fields, found the test-runner row here asked for an exit code its file never asks for). The count,
by agent and by day, goes in one report under its `ledger/reports/`.

**Then, only if the count is not zero:** a PostToolUse hook on `Agent` adds one line to the tool result its parent
reads: `return without its fields: <agent> lacks <fields>`. The return itself is passed through unchanged. If the
count is zero, no hook is built, and the report says so.

## 4.4 `zone-tool test --cached` on its own

Whether `zone-tool test --cached` runs in a plain repository with no codeteam variable set, and what it needs that
a plain repository lacks (the objective's question, for Tensile). One answer for Bob, no work order:
`/Users/bob/devlop/team-codeteam-jj/design/Designer-CodeteamJJ/ledger/reports/tatertot-4.4-zone-tool-cached.md`.
