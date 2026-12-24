# Dan hand recipes

Steps done by hand under the bootstrap-bypass house rule (Bob, 2026-12-18): only when a fix to Dan is blocked by Dan's
own fault, or by a tool the same fault stopped, and going back to the last working version does not clear it in
minutes. Do only the blocked step. Label the evidence "by hand". Put back anything moved in the same sitting. Write one
moot note in `codeteam/records` straight after: the commands, the evidence, what was put back, and the commit to go
back to. `M` below is the team's manifest; `land` is `<team dir>/land`.

## 1. Correct a stuck landing state file

For `land/v55-landing.json` when the landing tool has no verb that clears it, for example `back-out` refused because
`g7_started` is set and G7 ran no test.

1. Copy the file aside: `cp land/v55-landing.json <scratchpad>/v55-landing.before.json`.
2. Note the value you change, before and after, for example `g7_started: 2026-12-18T08:26:45-06:00 -> absent`.
3. Change that one key with a JSON parser (`python3 -c` with `json.load` and `json.dump`), never with sed.
4. Run the verb that was refused, for example `codeteam-land M back-out --hold <change> --because '<why>'`.
5. Check the refs: `git -C <repo> rev-parse integration <base>`.

Way back: copy the saved file over `land/v55-landing.json`, then run `codeteam-land M accept-positions` if a ref moved.

## 2. Install codeteam from one commit

The team's live checkout (its manifest repository) runs every tool, hook and loop.

1. Note the running commit: `git -C <live> rev-parse HEAD`.
2. Check that the live checkout is clean: `git -C <live> status --porcelain` prints nothing.
3. Put it on the commit: `git -C <live> checkout --detach <commit>`.
4. If `v2/` changed, restart each team loop: kill that team's `codeteam2 run`, then run
   `v2/bin/codeteam2 ensure-loop teams/<team>.toml`. A restart ends no session.
5. If `bin/codeteam-land` or the landing code changed, ask each landing, recheck and validation runner to restart.
   They restart between jobs.
6. Check the running commit again, and rerun the step that was blocked.

Way back: the same steps with the commit from step 1.

## 3. Clean the base clone

Every Ting overlay is built over the base clone's index, so a stray staged or modified file there keeps every overlay
"behind" (12-18: two staged files in the base clone stopped G7).

1. `git -C <base clone> status --porcelain`.
2. Save what is there: `git -C <base clone> diff HEAD > <scratchpad>/base-clone.patch`.
3. Restore those paths only: `git -C <base clone> restore --staged --worktree -- <paths>`.
4. `ccting sync <folder>` on the blocked folder. `ccting status --json <folder>` then shows `pendingChanges` all 0.

Way back: `git -C <base clone> apply <scratchpad>/base-clone.patch`.

## 4. Re-register a Dan folder with Ting

For a folder Dan made whose index reports "is not an overlay", or "not ready yet" with no end.

1. `ccting project remove <folder>`.
2. `ccting uninit --force <folder>`.
3. `ccting project register <folder> --base <base clone> --kind overlay`.
4. `ccting status --json <folder>`: `layerBuild.state` is `built` and there is no `incomplete-index` reason.

If the index comes back behind within minutes, run recipe 3 on the base clone first.

Way back: none needed. Dan registers the folder again on its next cut or join.

## 5. Publish one commit by hand

A fast-path fix: one commit on the develop tip, one fault.

1. Reproduce the failure on the last published commit, show it gone on the fix, and run the fix's own tests fresh.
2. `ccwuji evidence add hotfix-tested <commit>` with that evidence.
3. `ccwuji publish-hotfix <commit> --actor <name>`. The integrator runs it. If the guard refuses it to your seat, ask
   Dan-Creator.
4. `codeteam-land M accept-positions`, then move the zones onto the new base.
5. Install it (recipe 2) and tell the blocked team to rerun.

Way back: published history is never rewritten. Reinstall the last working commit (recipe 2), then fix forward.
