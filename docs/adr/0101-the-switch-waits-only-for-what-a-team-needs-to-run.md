# 0101: The switch waits only for what a team needs to run under ccwuji

Date: 2026-12-08. Decided by Bob, through creator #26955 (required): "Find a way to get the system switched; every time
we improve the tools waste goes down and throughput goes up. Stop the team from waiting on unneeded work, and focus on
the critical path items. Stop working serially, and stop inserting work that can be done after the switch." Written by
Designer-CodeteamJJ.

## What changed in the spec

§11, "Moving every team from jj to ccwuji", step 1. The move waited for every milestone 7 order to publish. Now it
waits for two things:
- ccwuji 0.9.0 as the floor (`CCWUJI_MIN_VERSION`);
- the milestone 7 work a team needs to run under ccwuji.

That work is shared's seams, land's wave A and zonetool's `ntpnrym`, plus two items of land's wave B: the setup's
folders, and `carry_receipts` for a ccjin team. The rest of wave B publishes after the move as its own landing: sets,
Kong's fold of his fix, and the back-out and re-land before a set. Until it does, a ccwuji team's set is refused with
words naming wave B.

## Why

No team has a landing set open (`v55-sets.json` is empty everywhere, creator #26955), so a team runs under ccwuji
without sets. Waiting for them held every team on jj for work no team needs at the move.

## Readings that are mine

Creator's list named wave B as sets, Kong's fold, and the back-out and re-land. I kept wave B's other two items
(Orc-Codeteam-jj #26844, items 5 and 6) on the path, because without them a team cannot run under ccwuji:
- **The folders (step 4).** `setup_repo` runs `ccwuji init`, the guard and the exclude, and makes no folder
  (`share/codeteam_jj_setup_repo.py:35-53` on main). So without wave B's folders step, every team's zone and
  integration folders would still be jj workspaces after its move.
- **`carry_receipts`.** On zone/land it refuses every join under ccwuji on a team that runs ccjin
  (`bin/land_v55/carry_receipts.py:22-24`: "ccjin receipts have no git form under history ccwuji yet"). Today that
  is codeteam-jj alone. Moved without it, codeteam-jj could join nothing, wave B's own fix included.

The freeze limit (creator #25410 (4)) holds: no check or test is dropped. The deferred work keeps its refusals until it
publishes.
