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
  - deadlines, which each team sets in its manifest;
  - state a dead process left;
  - the shared tool-fault log and its twice-in-an-hour alert;
  - the build queue's fixes;
  - installing a tool version beside the current one, with a smoke prove and a way back by itself;
  - creator not active after 10 minutes.
- **§1 principle 8.** "Through ccjin only" gains one exception: a direct test run under a live house-rule-2 hand-step
  record. A join that cannot tell whether two changes touch now runs wide; it no longer refuses with a hard error.
  Jin's exit 3 is a tool fault.
- **§5 step 1.** A tool-check finding of a rule about form is a warning and is counted. It never refuses a join.
- **§5 step 2.** "A pick it cannot make is a hard error" (Bob, 2026-12-12) becomes "A pick it cannot make runs wide".
  An exit 3 under Jin 2.0 is a tool fault, and the request does not join for want of evidence.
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
- **Deadlines live in each team's manifest.** The spec sets no values. Bob said each team sets its own, and team
  setup is creator's.
- **SPEC-time-limits §1 goes only for Dan's tools.** The seats' own rule, that an agent never puts a time limit on a
  command or kills one for being slow, is unchanged. The tool keeps the deadline, not the agent.
- **The tool-check's form rules.** The spec names Tao's comment rules, after Bob's own example. Which other Tao rules
  are about form is Tao's to say, and Tao's form rules warn (house rule 3, order 6).
- **A Tao finding of a rule that is not about form still refuses a join.** It is a fault in the code, as a failing test
  is, not a fault in the tool. Bob named only rules about form as warnings.

## Not changed
- **A failing test and a failing build** still stop work.
- **§22 step 1** already lets the orchestrator run a hotfix. §28 step 8 relies on it.
- **The charter.** Its always-true 4 already grants the orchestrator a hotfix.
