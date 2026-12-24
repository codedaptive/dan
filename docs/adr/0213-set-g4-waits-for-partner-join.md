# 0213: a set member's G4 waits for its partners' set work to join; partners kept across a resolve

- **Date:** 2026-12-23
- **Status:** accepted. Land's zit-partner-not-joined is saved as a11cdda02 and 2ad96aa13 and is not joined. The
  partner retention is Wuji's, not yet built.
- **Who decided:**
  - the designer, on Coord-land #47109, after Kong read §17 step 5 against land's refusal;
  - Bob, via creator #47018, for partner retention across a resolve;
  - creator, at 20:37, for `--force`.

## What changed in the spec

- **§17 step 4** gains "A partner whose set work has not joined". `zit` exits 5 before anything runs, naming the
  partner requests whose work their zone does not yet hold. The zone's other joined work goes on through §19's hold.
- **§17 step 5** says its "waits for none of its partners" is about approval only, and points at step 4.
- **§17's ccwuji list** gains "Partners kept across a resolve", Bob's ruling. Dan's regression row stays open, as an
  expected failure, until it passes against Wuji.
- **§32 step 3:** a removal keeps a folder with unsaved paths under `--force` too.

## Why

- **G4 cannot pass without the partner.** Step 4 merges each partner zone's newest commit. Until a partner's set
  work has joined, that commit lacks it. A set whose members compile only together then fails for a known reason,
  after spending the check slot. Refusing first, naming the partner, costs nothing and says what to wait for.
- **No contradiction with step 5.** Step 5's "waits for none of its partners" was written about Kong's approval: a
  member is reviewed as soon as it is ready. G4 comes before the squash, and its test needs the partner's code. So
  the member's squash already waited, but through a failure. The refusal makes that wait explicit, and step 5 now
  says so.
- **Independent work still moves.** §19 exists so that one dependent change does not hold a zone. Keeping the
  set member's change back lets the rest of the zone run the plain G4 and land.
- **Retention is Bob's ruling,** and it needs Wuji's code. The expected-failure row keeps the gap visible until
  Wuji closes it.

## Options not taken

- **Replace the refusal with an automatic §19 hold.** The coordinator names what is held (§19 step 1), so a tool
  that held changes on its own would be making the coordinator's call. The refusal names the cause, and the
  coordinator chooses whether to hold back and land the rest, or to wait.
- **Let G4 run and fail.** It spends the check slot on a known failure, and it reads as a fault in the member.
