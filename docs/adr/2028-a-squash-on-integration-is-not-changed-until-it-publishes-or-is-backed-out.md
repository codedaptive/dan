# 2028: a squash on integration is not changed until it publishes or is backed out

- **Status:** accepted. Land's port-1x-staged-squash (port of Dan 1.x ddafd4319) builds it.
- **Date:** 2026-12-24
- **Who decided:** the designer, porting Dan 1.x ADR 0232 (creator's BUG #48988, from Dan 2.x #48982 and Moot
  #90353), on creator #5380 and Coord-land #5534.

## What changed in the spec

- **SPEC v5.5 §7 step 1.** Once G6 has merged a squash onto integration, a rework of it is refused, exit 5, naming
  the landing, until that landing publishes or the squash is backed out. `approve` refuses, exit 5, an approval at
  another commit of that squash whose patch differs from the landed one's. A send-back is still allowed. The zone's
  work joined meanwhile goes up in its next squash after the move.
- **SPEC v5.5 §8 step 4.** "A rework is not refused once the squash is on integration" becomes "is refused". G8's
  re-read stays as the backstop for a commit made by any other path.

## Why

- **A changed squash wastes the landing's test run.** At Dan 2.x, approved 08f27fe57 was replaced by b93d86058 while
  it was staged and needed a back-out. At Moot, CorpusKit's d673fabc86 was replaced during an 85-step run. Nothing
  wrong was published either time, but the G7 each landing had run was thrown away.
- **The squash is the unit under test.** A withdraw is already refused on integration, and Wuji refuses a fold of a
  squash in a landing batch. The rework and the re-approval were the two ways left to change it there.
- **Nothing is lost by waiting.** The joined work stays on the zone and goes up in the next squash.

## Option not taken

- **Keep allowing the rework and let G8 take the member out.** It is safe, but it costs a second landing and, on a
  ccwuji team, a second G7.
