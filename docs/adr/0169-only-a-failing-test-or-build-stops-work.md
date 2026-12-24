# 0169: only a failing test or a failing build stops work

- **Status:** accepted, not built. Orc-Dan ordered the Dan parts as fast fixes:
  - land: g7-started-pid, join-rebase-first-hotfix, the hotfix verb and tool-check's form findings (#36316);
  - shared: cut-sets-upstream (#36228) and tool-fault-log (#36317);
  - hooks: hand-step-direct-tests (#36259);
  - buildq: queue-waste-fixes and dev-keeps-a-share (#36307).
- **Date:** 2026-12-18
- **Who decided:** Bob decided it on 2026-12-18 at 13:0x, as house rule 3, through creator #36310 (required). The full
  text is `METHOD-no-false-stops-2026-12-18.md`. The designer made the calls listed below.

## What changed in the spec
- **New: SPEC v5.5 §28, "Only a failing test or a failing build stops work".** It covers:
  - the two kinds of exit;
  - Dan's slower paths;
  - deadlines, which each team sets in its manifest, with Dan's defaults where a manifest sets none;
  - state a dead process left;
  - the shared tool-fault log and its twice-in-an-hour alert;
  - the build queue's fixes;
  - installing a tool version beside the current one, with a smoke prove and a way back by itself;
  - creator not active after 10 minutes.
- **§1 principle 8.** "Through ccjin only" gains one exception: a direct test run under a live house-rule-2 hand-step
  record. A join that cannot tell whether two changes touch now runs wide; it no longer refuses with a hard error.
  Jin's exit 3 is a tool fault.
- **§5 step 1.** A tool-check rule finding is a warning and is counted, whatever the rule. It never refuses a join.
  This was first written for rules about form only and was widened the same day (see the calls below).
- **§5 step 2.** "A pick it cannot make is a hard error" (Bob, 2026-12-12) becomes "A pick it cannot make runs wide".
  An exit 3 under Jin 2.0 is a tool fault, and the request does not join for want of evidence.
- **§8 "While G7 is running", and §11** (added the same day, request spec-rule3-deadlines; land's g7-started-pid,
  Orc-Dan #36468). An add to the batch, and a back-out on request, were refused once G7 had started. Now they are
  refused only while G7 is running. A G7 mark whose `g7-run` is dead, whose pid another process holds, or that names
  no pid counts as absent (§28 step 4).
- **§11, back-out on request** (the same request; Coord-land #36466). Back-out is still refused while G7 runs, with
  two exceptions where G7's record can never publish:
  - a stale batch, whose base the tool no longer holds;
  - an untested batch, whose G7 recorded no result IDs after a Jin or Ting refusal.

  A live G7 run on that tree is stopped first. Approvals stand.
- **§28 step 6, the build queue** (the same request; buildq's dev-keeps-a-share, Orc-Dan #36468). No class takes
  every ccjin slot. Dev keeps a share, 2 by default, and the share binds the team guarantee and the quick lane too.
- **§11, the evidence it records** (request spec-rule3-lines-2; creator #36400 item 1, required; land's
  verdict-accepts-by-hand, Orc-Dan #36512). On a team that runs ccjin, a G7 that `g7-run` could not run because of
  a tool fault may pass by hand. The integrator records a `by-hand-g7` evidence record naming the fault and the
  output file, and `land-verdict pass` records `g7-passed` on the tip. A G7 that ran and failed never passes by hand.
- **zone/docs/SPEC.md, the slot reaper** (the same request; buildq's slot-deadline-reaper, Orc-Dan #36512). "The
  runner never kills a slot job" is replaced. A slot with no live child and no output for 20 min is reaped and
  requeued at the front. A live child that is silent is logged. A slot job past its wall time, 90 min or 180 min for
  G7, ends as tool fault `wall-time`. The settings are buildq's `queue.toml` keys.
- **§4 step 1 and §11's held Wuji lock.** Waits that had "no deadline" wait up to the team's deadline, then report a
  tool fault.
- **SPEC-time-limits.** A status line says that its §1 is replaced for Dan's tools by §28 step 3. Its §2 to §4
  stand.

## Why
- **Bob's rule is newer than both rules it replaces,** and he gave both of them:
  - the hard error of 2026-12-12: "Can't pick the tests = hard error … Never a fallback to more tests";
  - local commands with no time limit, 2026-11-28.

  His house rule names the slower path itself: "Ting not ready: run wide". It also names the deadlines: "Every wait and
  every run has a deadline … Each team sets its own".
- **"Missing evidence never counts as a pass"** is in the rule. So a Jin exit that still refuses keeps the request out
  of the zone. It does so as a logged tool fault, not as a hard error, and work elsewhere goes on.
- **The rest of §28** is the rule's text for Dan's parts, which creator listed in #36310. The details are the
  orders' to build, and the docs seat writes them into the spec from what lands (§26 step 4).

## Calls made here that Bob may revisit
- **Deadlines live in each team's manifest, and Dan has defaults** (added the same day, request
  spec-rule3-deadlines). Bob said each team sets its own, and team setup is creator's. But the floor needed values
  to build to, so the Director asked for a decision. The designer adopted Orc-Dan's values (#36328) as the defaults
  for a manifest that sets none:
  - a slot with no live child and no output for 20 min is dead, and is requeued at the front;
  - a live child silent for 20 min is logged, not killed;
  - wall times are 90 min for a zut or zit prove and 180 min for G7;
  - every wait logs a fault at 30 min and goes on.
- **A stranded landing is a false stop** (§11).
  - On 12-18 the 12-17 hooks and runtime batch sat on integration on a base that hotfixes had moved. Back-out refused
    after `g7_started`, and a fail verdict refused with no result IDs, so the tool had no exit (Orc-Dan #36091).
  - Creator cleared it by hand by stopping the G7 run, clearing the mark and backing the batch out, with the
    approvals kept (#36108).
  - The refusal protects a G7 run whose record can still publish. A stale or untested batch has no such record.
- **Approvals stand after either back-out.** Orc-Dan's order dropped them for a stale batch.
  - The designer kept them, with Coord-land and Kong. §1 principle 7 carries an approval while the squash's own
    patch is unchanged, and G6 checks each approval again when it takes it (§8 step 1).
  - Dropping them would be a second review with no unrecoverable error to defend it.
- **One fault, one line** (§28 step 5). From Jin 2.1.1, Jin writes its own fault lines (SPEC-jin 13.5), and a caller
  that wrote a second line would trip the twice-in-an-hour alert on a single fault.
- **SPEC-time-limits §1 goes only for Dan's tools.** The seats' own rule, that an agent never puts a time limit on a
  command or kills one for being slow, is unchanged. The tool keeps the deadline, not the agent.
- **Every tool-check rule finding warns, not only form rules.**
  - The designer first wrote that a finding of a rule that is not about form still refuses a join, because Bob named
    only rules about form as warnings.
  - Orc-Dan widened land's order (#36354, after creator #36349's `programs-run-only-in-procio` case) and kept the
    wide build (#36485). The designer takes the wider reading: the rule's first line says only a failing test or a
    failing build may stop work, and a rule finding is neither.
  - The findings are still recorded and counted, and reviewers still list a breach in changed code.
- **The dev share binds the team guarantee and the quick lane** (buildq's `Chose:` line). Every land job that held
  all 8 slots on 12-18 held its slot under the team guarantee, so a share of the shared pool alone would not have
  freed one.
- **A G7 passed by hand records `g7-passed`, not a new name** (land's `Chose:` line, which leaves it to Bob).
  - The publish rule names four proofs. `g7-passed` already means a G7 that passed outside ccjin, and the
    `by-hand-g7` record beside it names the fault and the output file. A fifth name would need every team's rule
    rewritten (`ccwuji init --replace`).
  - Only a G7 that could not run passes by hand. A failing test still stops the publish, so the rule's one real stop
    stays.

## Not changed
- **A failing test and a failing build** still stop work.
- **§22 step 1** already lets the orchestrator run a hotfix. §28 step 8 relies on it.
- **The charter.** Its always-true 4 already grants the orchestrator a hotfix.
