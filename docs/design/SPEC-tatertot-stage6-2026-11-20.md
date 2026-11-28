# Tatertot Stage 6: tests no larger than the code (the mechanics)

Designer-CodeteamJJ, 2026-11-20, for Bob's #7586. The items and what each is done by are objective tatertot's
Stage 6 (`~/dev_docs/forge-design/12-OBJECTIVE-tatertot.md`, "Stage 6"); the evidence is
`test-bloat-study/HANDOFF-for-planning-model.md` and the plan, its decisions and its order of work are
`25-PLAN-test-economy-2026-11-20.md`, both beside it. This file rules only what those leave to the designer: where
6.1's count runs, what 6.2's counter calls a test line in Rust and Swift, and what G9 runs under 6.3. Nothing here
holds or refuses work; 6.2 item 6 refuses a finding (plan decision 6).

The stage is done when every zone's test lines are no more than one and a half times its code lines, in total too,
and a quiet-machine validation run is under 15 minutes. The ratio is Bob's (2026-11-20, creator #7654, decision 5: "at
most 1.5 lines of test per line of code"; one to one would need a rewrite of the suite) and stands over the
objective's "no more than its code lines". Most of this stage's clean-up (6.4) and of its rebuild of the
test suite against each zone's interface (6.5) is done in the conversion (`24-PLAN-codeteam-jj-conversion-2026-11-20.md`,
section 4: step 1 item 1 the clean-up, items 2 to 4 the rebuild; step 3 proves it and step 4's review checks that no
behaviour lost its last test); 6.2 follows the conversion (its section 6, After 1); 6.1 (c) and 6.6 are in
`25-PLAN-test-economy-2026-11-20.md`.

## 6.1 The done list is counted when a lead starts on it

**(a) The count:** done, before the patches go in. Designer-CodeteamJJ `ledger/reports/tatertot-6.1-done-lists.md`:
20 orders, 54 done items, 23 of them (43%) stating what goes in and what comes out; two orders with no done list;
nine with no item in and out, five of those naming tests as the done item.

**(b) The form** of a done list is the catalog's (creator), installed with the study's patches: a list under a
`Done when` heading, each item what goes in and what comes out at the zone's interface, the failures the order wants
handled as items too.

**(c) The count when an order starts.**
- **Where:** a PreToolUse hook on the Agent call that starts a `request-lead`. That call is where an order starts in
  both flows: under v5.4 it cuts the tree (the WorktreeCreate hook, which sees only the agent's name), and under v5.5
  it follows `wo-cut`. The brief the lead gets is the one that sizes its tests, so that is the text counted. Where the
  prompt names an order file under a `ledger/orders/` folder instead of holding a done list, the hook reads that file.
- **What counts as a done item:** a top-level list line (`- `, `* `, `1. `) under a heading whose first word is
  `Done` (`## Done`, `## Done when`, `## Done means`, `**Done when:**`), up to the next heading. An indented line
  belongs to the item above it. An item that starts "Nothing else" is a scope line and is not counted. A paragraph
  under the heading, with no list, is no list.
- **What it prints:** to the coordinator, one line beside the call: `done items: N`; with none, `NO DONE LIST: this
  order names no done items` instead. The call goes ahead in both cases.
- **What it keeps:** one line per start in `<land dir>/done-lists.jsonl`: time, zone, the brief's first heading, N.
  Plan step 1's measure and the weekly report (6.6) read it.
- **Proof:** one table test of the counter, cases as rows (each heading form, an indented line, "Nothing else", a
  paragraph, no heading, a prompt that names an order file); one test that the call is never refused.

**Not chosen:** `wo-cut --brief <file>`. Under v5.4 the tree is cut by the WorktreeCreate hook, which never sees the
brief, and an argument the coordinator must remember to pass is a rule in prose, which the objective forbids ("No new
prose"). Judging whether an item states in and out: that is a reading, and the count is the check a script can make.

## 6.2 The landing tool's counter in Rust and Swift

The order is `test-bloat-study/orders/1-landing-tool.md` as written (its six points, one table test each), plus a
seventh from the conversion plan (section 6, After 1): the PUSHED line also flags lines added to a code file already
over 150 lines, as a flag that holds nothing. Its test
line rule is the study's `scripts/classify.py` (a file under a folder named `tests` or `test`, or named `test_*`,
`*_test.py` or `conftest.py`); code is what that script calls code. Before any ratio is quoted for a compiled team,
two rules are added:
- **Rust (`.rs`):** a file under a crate's `tests/` folder is test. In any other `.rs` file the lines of an item marked
  `#[cfg(test)]`, from the attribute to the item's closing brace, are test lines and the rest are code. An added line
  is placed by the file after the change, a removed line by the file before it.
- **Swift (`.swift`):** a file in a test target is test: its path has a folder named `Tests` or ending in `Tests`
  (SwiftPM's `Tests/<Name>Tests/`, Xcode's `<App>Tests/`). Everything else is code.

Each rule gets rows in the counter's table test: a Rust file with an inline test module (added lines inside and
outside it, a removed line inside it), a crate `tests/` file, a Swift test target file and a Swift source file.

## 6.3 G9 runs the tests between zones and the drive, not each zone's own

Branch flow v5.5 Stage 7 step 3 says it (changed with this file). For the flow codeteam-jj runs today, the validation
runner's list is changed the same way, beside the side-by-side runner (#7499): the list keeps the RITs and the
validation drive and drops each zone's own test folders, each folder by the kind the team gives it. The hand-back
lists each folder and whether validation runs it, and the quiet-machine validation time.

## 6.4 and 6.5 The clean-up and the rebuild: the one guard

The orders are `test-bloat-study/orders/2-suite-cleanup.md` (6.4) and one per zone for the rebuild (6.5), largest
ratio first; both are the orchestrator's. On every deletion Kong checks that no behaviour lost its last test. A
behaviour that a SPEC, an INTERFACE or a work order's done list names keeps a test. A behaviour no document names,
whose last test would go, is listed in the batch's return, and its test stays in the tree while the rest of the
batch lands. The orchestrator sends the designer that list, one REQUEST per batch. The designer names each behaviour
in its zone's SPEC or INTERFACE, so it keeps its test, or retires it by name in one settled entry, and the test goes
in the next batch.

## 6.6 The weekly measures

The study's section 9, re-run each week with its own scripts by the orchestrator, into its report: test lines added
per code line added (aim under 1.5), test lines against code lines per zone (aim 1.0 or less), tests per product
function, fix requests filed a day, share of unit tests that use a fake, median validation run (aim under 15 min).

## Item 2.6, changed with this stage

Objective tatertot's item 2.6 (a test's kind checked by script) now reports only tests a change adds; its fix is
"file it as a ZIT; do not fake, and do not split"; it is never run over tests that have landed. It is built with
Stage 2 (it waits on Tao, `cctao`), and is recorded here so the order cut for it carries the changed text.
