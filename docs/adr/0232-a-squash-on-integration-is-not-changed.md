# 0232: A squash on integration is not changed until it publishes or is backed out

- **Status:** accepted, not built. Land builds it after its current squash, apart from the current batch (creator
  #48988).
- **Date:** 2026-12-24
- **Who decided:** the designer, on creator's BUG #48988, from Dan 2.x #48982 and Moot #90353 and #90354.

## What changed in the spec

- **SPEC v5.5 §7 step 1.** Once G6 has merged a squash onto integration, a rework of it is refused, exit 5, naming
  the landing, until that landing publishes or the squash is backed out. `approve` refuses, exit 5, an approval at
  another commit of that squash whose patch differs from the landed one's. A send-back is still allowed. The zone's
  work joined meanwhile goes up in its next squash after the move.
- **SPEC v5.5 §8 step 4.** "A rework is not refused once the squash is on integration" becomes "is refused". The
  re-read at G8 stays as the backstop for a commit made by any other path, and for the time before the refusal is
  built.

## Why

- **The old contract was safe but costly.** A rework approved again after G6 took that member and its set partners
  out at G8, and the rest landed again with a second G7 (tao #27457 was the case it fixed). That is what happened
  at Dan 2.x, where approved 08f27fe57 was replaced by b93d86058 while staged and needed a back-out. At Moot,
  CorpusKit's d673fabc86 was replaced by afba35800c during an 85-step run. Nothing wrong was published either time,
  but each time the landing's test run was wasted.
- **The squash is the unit under test.** A withdraw is already refused on integration (§7 step 6), and Wuji already
  refuses a fold of a squash in a landing batch (§11). The rework and the re-approval were the two ways left to
  change it there.
- **Nothing is lost by waiting.** The joined work stays on the zone and goes up in the next squash, as §8 step 4
  already said of a rework not approved again.
