# 0153: a join that cannot pick its checks refuses

- **Status:** accepted, not built. Coord-land builds it after the combined land commit (set-path-fixes,
  join-g1-split-groups, rule 19) joins (creator #33806, item 2). Creator switches the live hotfix when that commit
  joins.
- **Date:** 2026-12-12
- **Who decided:** Bob, 2026-12-12 17:00, in the jin-refuses brief
  (`/Users/bob/dev_docs/forge-design/jin-refuses/BRIEF-2026-12-12.md`), rule 2: "Can't pick the tests = hard error,
  naming the cause and the owner (unresolved calls in <files>, Ting index incomplete, tests with no read record).
  Nothing runs. Never a fallback to more tests." The brief's Dan part says rule 19's "unresolved -> rerun every
  unproven check" becomes a hard error. Creator relayed it in #33806. The designer folds it into the spec here.

## What changed in the spec
- **SPEC v5.5 §5 step 2** gains a bullet under "G1 after the rebase runs only where the two changes touch": "A pick it
  cannot make is a hard error".
  - The join cannot pick its set when `ccting affected` cannot answer for a file in Z or R. That happens when a call
    in the file stays unresolved, or when ccting reports its index incomplete.
  - The join then refuses. Nothing runs, the request is not joined, and its folder and commits are kept.
  - The refusal names the cause, with the files that hold the unresolved calls, and the owner of the fix. For a call
    in the repository's own code, the owner is the lane that declares the repository's resolution rules in Ting's
    project config. For an incomplete index, the owner is Ting.
- **SPEC v5.5 §1 principle 8,** in "The one exception: a rebase at join": a join that cannot tell whether the two
  changes touch refuses and runs nothing. It never falls back to running every check ccjin reads as not `proven`.

## Why
- Land read an unresolved `ccting affected` answer as no answer and fell back to running every check of the request
  that ccjin read as not `proven` (Coord-land #33601). Ting cannot read Dan's `host.<name>` calls, so on this
  repository every join fell back, and Dan's changes ran whole groups for 45 minutes.
- A fallback hides the cause. The cost grows, and nobody is told to fix the wiring. A hard error names the files and
  the owner, so the cause gets fixed once.
- Across the Mac, ccjin ran 7,742 checks in 18 hours, and only 13% were answered from a receipt (the brief).

## Not taken
- **Keeping the fallback until Dan's wiring is declared.** The brief orders the hard error once the combined land
  commit joins. Dan's declaration of its `host.<name>` wiring is its own item (creator #33806, item 3), and the
  refusal names its owner.

## Left to others
- **`ccjin prove <change>`.** The brief gives the gates one call, `ccjin prove <change>`. It answers with the tests that
  reach the change, or a refusal. Its answer is set in SPEC-jin by Designer-Jin. When Jin ships it, Coord-land
  switches the gates to it (creator #33806, item 2). The SPEC v5.5 gate lines follow SPEC-jin's text then.
- **The form of the declaration.** Ting's spec sets the form of a declared resolution rule (Designer-Ting). The lane
  Orc-Dan picks writes Dan's.
