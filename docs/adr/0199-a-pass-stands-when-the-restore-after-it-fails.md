# 0199: A zone test pass stands when the restore after it fails

- **Status:** accepted. It is built already, at zone/land f0b8cdae3 and c7a2badbf. The spec now says it.
- **Date:** 2026-12-23
- **Who decided:** the designer, answering Orc-Dan's decision request (#45525, moot fact "decision needed dan
  restore-before-pass"). It takes Orc-Dan's option A over creator's #45481, which asked for B on behalf of Dan 2.x.

## What changed in the spec

SPEC v5.5 §28 step 3 gains a bullet:
- A zone test run's pass is recorded when its tests pass, for the commit they ran on.
- The folder restore that follows waits on a held lock as any wait does. Any other refusal it meets is a named tool
  fault.
- Neither takes the pass back.

## The options

- **A, keep the order** (Orc-Dan's pick, and the code today). The pass is written when the tests pass, and the
  restore follows.
- **B, record after the restore** (creator #45481, from Dan 2.x's reruns of 1,785 tests). The pass is written only
  once the restore succeeds.

## Why A

- **The pass is about the tested commit.** What happens to the folder afterwards cannot make those tests fail.
- **A held lock cannot cost the pass.** The restore waits on a held lock and never gives up (§28 step 3). Under B, its
  only failures are tool faults, and each one would throw away a true pass and rerun the zone's tests. Principle 7
  allows a second run only where it prevents an unrecoverable error, and this one prevents none.
- **B would not have stopped 2.x's reruns.** They came from these two land commits being missing on 2.x (Orc-Dan
  #45525). Taking the commits over fixes them.
