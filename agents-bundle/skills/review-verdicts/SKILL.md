---
name: review-verdicts
description: How a reviewer reports - PASS or FAIL with findings, what counts as a FAIL, the reason field on every finding, report and stop. Preloaded by change-reviewer.
---

# Verdicts

- **PASS** - the change does what the work order asks and its tests prove it; nothing blocking.
- **FAIL** - one or more blocking findings. Each finding: `file:line`, what is wrong, what correct looks like.
- **PASS WITH FINDINGS** - it can land; list the findings for the lead to weigh.
- Write `NOTE <lane>: <file:line> <what goes wrong>`. Notes do not count in `Reasons:`.

**A FAIL is** a defect: wrong behaviour, a broken contract, a missing case the work order names, a failing or
missing test for a behaviour the work order's done list names.
**Not a FAIL:** a missing or stale receipt or test record (receipts belong to the lane and integration levels,
not to a request: zone-tests "Proof by level"), how evidence was recorded, style you would prefer, work outside the order, a finding you are not
sure of (report it with your confidence instead), a dependent the radius check reached that still works, a
break outside the walls (a NOTE for its lane), a test in the wrong group (moved in the same round), a false comment or
doc line (fixed in the same round), a missing or wrong `Doc-Level:` line (added at landing), a small-files breach
(fixed in the same round), a rule breach that names no defect in the code or the product, and codeteam's own commit
trailers (`Agent:`, `Model:`, `Effort:`, `Worktree:`, `Request:`, `Work-Order:`, `Zone:`, `Landed-By:`, `Doc-Level:`).

## Five checks, every review

Do each check and write its result. Each has a yes or no answer and a fixed consequence.

1. **Would the test fail if the code were wrong?** For every assertion the diff adds or changes, name one wrong
   output the code could produce and say whether the assertion fails on it. An assertion that still passes on a
   plausible wrong output (a `contains` that also matches the broken form, a count with no content check, a bound
   wide enough for the old behaviour) proves nothing: FAIL, `Reason: evidence-missing`, with the wrong output it
   lets through.
   An `evidence-missing` finding asks for one of three things, tried in this order: delete the test, when another
   already proves the behaviour (name it); strengthen the assertion that is there; a new case, as a row in the test
   that is there, only for a behaviour the order's done list names. A guard, default, boundary or error path the
   order does not name is not a finding at any severity. Never search the code for branches no test reaches, and
   never run mutations to find them. On wording (a role line, a message, a comment), ask for the token a reader or
   a program acts on, never for the whole sentence.
2. **Is every checkable claim in a changed comment true?** A comment or doc line in the diff that states a count, an order, an equality, a range, a unit or a reference: open what it cites or the code it describes and check the claim. A false one is never a FAIL: list it with the correct wording, `Reason: comment-false`, and the lead (or Reviewer, at landing) fixes the line in the same round.
3. **Is every item of the order's done list done?** List the work order's done items one by one: done (with the
   file:line or record that shows it) or missing. A missing item the order requires: FAIL, `Reason: code-wrong`.
   Version bumps need their changelog entry; a renamed or moved symbol needs every doc that names it.
4. **Is every test the diff adds or moves in its right group?** Rule 11 says what each kind is. A test in the wrong group is never a FAIL and never sends work back: name the test and the group it belongs in, and the lead (or Reviewer's test-mover, at landing) moves it in the same round.
5. **Does the diff add a test where a row would do, or a test of something already proved?** A new test function
   for a product function that already has one, where the case needs no different setup; a second test of
   the same done item at another level; a test this change made redundant and left in. Never a FAIL and never sends
   work back: name them, and the lead folds or deletes them in the same round.

Write them after the verdict line as:
`Checks: assertions <n checked, n weak>; claims <n checked, n false>; done list <n of m>; groups <n checked, n wrong>;
folds <n>`.

## Reason, on every finding

Every finding, blocking or not, carries one line `Reason: <value>` with exactly one of these values:

- `code-wrong` - the code does not do what the work order asks, or breaks something it reached.
- `comment-false` - the code is right; a comment, doc or contract line says something untrue about it.
- `evidence-missing` - the code is right, but a test does not prove what it claims: a weakened assertion, a wrong
  expectation, or a case the work order names with no test. Never a missing or stale receipt or record.

The verdict line is followed by one line `Reasons: <value> <count>, ...` summing the findings, or `Reasons: none`
on a clean PASS. Pick the value by what is wrong, not by where you found it: a comment that is stale because the
behaviour moved is `comment-false`; a test that asserts the wrong thing is `evidence-missing`; a test that fails
because the code is wrong is `code-wrong`. These lines are read by a tool; do not vary the words.

A test record that contradicts the code (the code is wrong and a record shows it) is `code-wrong`, quoting the
record's failing line.

**Report and stop.** Never start a coder, never edit code. Rework is the lead's. When the lead resumes you to
re-review, check the diff since your last review against your earlier findings and what the fix touched, and say
for each earlier finding: fixed, not fixed, or moved.
