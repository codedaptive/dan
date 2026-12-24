# 0217: tool-check follows a forward partner move only outside the member's reach

- **Date:** 2026-12-23
- **Status:** accepted. Land builds the refusal as a fix-forward on set-merge-follows-partners (c8e39d529).
- **Who decided:** the designer, on Coord-land #47525, taking land's and Kong's recommendation. Land asked whether
  this was a question for Bob. It is not: it applies a rule §17 already has to one more step.

## What changed in the spec

SPEC v5.5 §17 step 3, under "A pass stands", gains "The same rule for tool-check":
- a partner side that moved forward past the tip ccwuji recorded counts as on the merge only when no moved commit
  touches the member's reach;
- a move that touches it puts the folder off its merge, and tool-check refuses with the off-merge line, naming
  `ccwuji folder refresh <folder> --with <partner>`;
- a side that moved back, was rewritten, or has no recorded tip stays refused.

## Why

- **One rule for one question.** "A pass stands when the partner commits that moved since it ran touch nothing in
  the member's reach" already governs G1 across partner moves, and the join enforces it through `pass_stands`.
  c8e39d529 made tool-check accept any forward move, whatever it touched. A Tao pass the join carries could then
  have been judged on partner content the member's files no longer meet, which is the case "A pass stands" excludes.
- **Global rule 10 holds.** Outside the reach, the move cannot change what the member's files are judged against,
  so the pass carries and nothing reruns. Inside it, the inputs changed, so a new check is defended.
- **No new stop.** The refusal names the refresh that puts the folder on the current merge, and the check runs
  there.

## Option not taken

- **Accept every forward move.** It is simpler, but it lets tool-check and the join disagree about the same move.

## Amendment 1 (2026-12-23): the off-merge line names the join (creator #47697)

The refusal named `ccwuji folder refresh <folder> --with <partner>`. Wuji refuses that verb for a request. The line
now names `codeteam-land <manifest> join <request>`, which puts the folder on its current merge, as land's
off-merge check already says.
