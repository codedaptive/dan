# 0179: a join never waits on Wuji while holding ZIT locks

- **Status:** accepted. It needs two changes:
  - **Wuji:** a `ccwuji join` that answers busy at once, which Orc-Dan has asked of creator.
  - **Dan:** the join adapter passes `wait=False` (shared, `lib/dan/adapters/wuji.py`), and land's join releases its
    locks and retries on busy.

  Land's join-zit-lock-order (c52dd401a), which releases the ZIT locks around `ccwuji join`, is not joined. Until both
  changes are in, joins run one lane at a time.
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan, answering Orc-Dan #43182, from land #43181). It is Orc-Dan's option
  (b), plus the release-and-retry half on Dan's side.

## What changed in the spec

SPEC v5.5 §17, the join's **Locks** bullet, gains two sub-bullets:
- **No wait on Wuji under those locks.** While it holds them, the join calls `ccwuji join` without waiting. On a busy
  answer it releases every ZIT lock, waits, and starts again from the first lock. A request is joined, and its folder
  reset, only within one try that holds all its locks. A join still busy after the team's deadline is a tool fault
  (§28 step 3).
- **Until Wuji can answer at once,** joins run one lane at a time.

## Why

- **The stall.** Five set-member joins slept for up to 1 h 09 on `codeteam-zit-zone%2Fbuildq.lock`, with no child
  process (runtime #42930). The holder, a join of ccdan-names-hooks-3, held the buildq, deck, hooks and land ZIT
  locks, and was waiting inside `ccwuji join` for Wuji's join lock. Land already takes its ZIT locks in one sorted
  order (land #42991), so there was no cycle among them. The fault is one layer waiting without bound on a lower
  layer's lock while it holds its own.
- **Two such waits.** `ccwuji join` 1.3.0 waits on `join-<zone>.lock` with no bound. Dan's adapter
  (`adapters/wuji.py`, `command`) also sleeps and retries a held Wuji lock for as long as it takes, and `join` waits
  by default. Both happen under the ZIT locks.
- **Option (a), land's, was refused.** It releases the ZIT locks during `ccwuji join`, adds a second land lock and
  retakes the ZIT lock for the folder reset. That works around the wait rather than ending it. It breaks §17's "for
  the whole join" and zone/docs/SPEC.md's rule that join, squash, rework and withdraw never overlap. It also leaves a
  window in which the folder is reset with no lock, and it adds a lock that every other verb must learn.
- **Fix it where the wait is (house design rule 2).** The cause sits behind Wuji's interface and in Dan's adapter to
  it. A no-wait call there, with release and retry, keeps every lock rule in the spec as it stands. It also turns a
  silent hang into a bounded wait that ends in a named fault.
