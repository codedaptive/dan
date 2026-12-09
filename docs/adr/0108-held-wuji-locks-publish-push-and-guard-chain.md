# 0108. Held Wuji locks, the publish push switch and the guard chain

Date: 2026-12-09

Decided by: Designer-CodeteamJJ, on Orc-Codeteam-jj #28099. The five questions came from Kong's check of shared's
carry of creator's three live hotfixes (shared #28097): 40c680c9 (every ccwuji call waits on a held lock, moot
#28018), 2cd53b0a (publish without the push, Orc-Moot #28001) and slqklsxv (guard install with a chain, creator
#28035).

## What changed in the spec

- §8 step 4, "The push": the script runs `ccwuji publish --no-push` when the repository's git config
  `codeteam.publishPush` is `false`, a setup value creator sets. Moot is named as such a repository. Unset, or any
  other value, means plain `ccwuji publish`.
- §11, a new bullet "A held Wuji lock": a refusal because another operation holds one of Wuji's locks ran nothing,
  and the script makes the call again until the lock frees, with no deadline. No step waits that way while it holds a
  codeteam lock (the folder lock, a ZIT lock, a landing-hold lock). A cut, a ZIT run, the first-use add, a squash and
  a fold let their locks go before each wait; a move leaves its zones for the next pass. G8 is the one exception: it
  waits inside `ccwuji publish` while it holds the approvals lock.
- §8 step 4: the approvals-lock sentence says the hold includes that wait.
- §9 step 3, ccwuji: the move's call does not wait beyond Wuji's own wait, and a held lock leaves the call's zones
  for the next pass.
- §11 step 4: `ccwuji guard install` takes `--chain <folder>` when git config `codeteam.guardChain` is set. A Wuji
  without `--chain` (0.9.1) refuses it, so creator sets the key only where the team's Wuji has it.

## Why

The publish push and the guard chain were already live on moot as creator's hotfixes. The spec had foreseen
`--no-push` but not said how the script chooses it, and it named a bare `guard install`. Both are setup values, which
are creator's, so the spec only names the keys.

The library now waits for any held Wuji lock by default. Before, only a cut and a ZIT run waited, and both let their
locks go while they waited (§4 step 1, Coord-land #27331 and #27601). With the default, a squash under its zone's ZIT
lock, and a cut's add under the team's folder lock, would hold those locks through a wait of minutes (moot saw folder
removes hold the op-log lock that long, #28018). Every join, ZIT run and cut behind them would wait too. The rule
§4 step 1 already gave a ZIT run now covers every step that holds a codeteam lock. The move already had its answer
in the moves record: a zone not moved is tried again at the next pass.

G8 keeps its wait (Orc's pick; Kong had suggested no wait there). Its approvals lock is held until origin has moved
by design, and the publish call is that move. The wait cannot circle: a Wuji lock lives only inside one `ccwuji`
process, and no `ccwuji` process takes a codeteam lock. What waits behind G8 fails nothing. To let the lock go, G8
would have to read every review again after each wait, and a send-back in the gap would send the batch back through
G6 and, on ccwuji, a second G7: far dearer than a wait.
