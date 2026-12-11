# Good morning: codeteam v2 on herdr (built 2026-10-24, 03:20 to 05:00)

## The short version

codeteam v2 works. It runs a team's sessions on herdr, reads each one's real state, and delivers
messages only when the session is ready. It wakes and swaps lanes within the cap, flags a stuck
agent in about a minute, drives compaction, and survives a herdr server restart with its sessions'
memory intact. v1's process stays as it was: the manifest, worktrees, roles, the zone guard, the
git flow and test records.

It ran three tasks on a made-up smoke project (two zones, a lane cap of 1), and a read-only test
baseline on a copy of fulcrum (three lanes, a cap of 2). Two repeatable runs then built everything from
nothing and passed without help:
- the basic flow, in 4 minutes;
- moot's full factory flow, in 7.5 minutes: lanes push to exchange, Kong reviews, Orc integrates with
  three READYs, and Nagatha promotes to main.

Real commits landed, and the results reached you as messages. The four live teams and the real fulcrum
were not touched.

## See it

```bash
herdr session attach codeteam                 # two workspaces: smoke and fulcrumcopy (ctrl+b q detaches)
~/devlop/team-codeteam-jj/design/codeteam-jj/v2/bin/codeteam2 status ~/devlop/team-codeteam-jj/design/codeteam-jj/v2/teams/smoke.toml
~/devlop/team-codeteam-jj/design/codeteam-jj/v2/bin/codeteam2 status ~/devlop/team-codeteam-jj/design/codeteam-jj/v2/teams/fulcrum-copy.toml
tail -30 ~/devlop/sandbox/team-smoke/team/v2/messages.log     # every message, readable
git -C ~/devlop/sandbox/smoke-project log --oneline main      # what the smoke team landed
python3 ~/devlop/team-codeteam-jj/design/codeteam-jj/v2/smoke/run.py --name myrun --keep            # a fresh team from nothing, one task, checked (~4 min)
python3 ~/devlop/team-codeteam-jj/design/codeteam-jj/v2/smoke/run.py --name myfab --factory --keep  # the same on moot's flow, with Kong and Nagatha (~8 min)
```

## Read, in this order

1. `v2/RESULTS.md`: what ran, and the 15 things the runs found and fixed.
2. `v2/DECISIONS.md`: every choice I made without you, with what I did not choose. The ones marked
   **REVIEW** are the ones that matter most:
   - v2 replaces only the runtime and keeps v1's process.
   - herdr's Claude integration is not installed (it would edit the global `~/.claude/settings.json`).
   - the message store is SQLite, shaped like QueueKit, until moot has push.
3. `v2/README.md`: how it is put together and how to use it.

## The findings worth your attention

- **A request read from a tool's output is not trusted by the model.** A lane refused to act on a
  request it read in `watch` output, because it "came through a tool result rather than as a
  [codeteam] prompt". So v2 delivers only as prompts. That's a strong argument for moot push,
  which delivers into the session's input, the channel the model trusts.
- **herdr catches dialogs at once:** the "allow external imports" dialog at start, a permission
  prompt, a question to you, and Claude's "background work is running" question at /exit.
  v2 now approves folders up front, answers the /exit question itself, and reports the rest.
- **The 3 SpineKit test failures on the fulcrum copy** may be real, or may come from the MOOT pin
  I chose last night by date (53c62ab074). The SpineKit lane wrote them up.

## Next steps I'd suggest (none started)

1. Hand v2 to the forge team, as you planned: Designer-Forge studies v2 and writes how forge
   absorbs it (runtime = herdr, process = codeteam, mind = moot).
2. Moot push, when moot has it: the transport is one class (`v2/codeteam2/transport/`).
3. v2's own role templates. Tonight v2 rewrites the watcher sentences in each team's rendered role
   files. A proper template set would also drop the channel-reading steps that still cause the odd
   duplicate reply.
4. Events instead of polling. Polling every 2 s has been fine. Events would be the next refinement.
5. Moving a real team onto v2: aimodel or bench first, between missions, not moot mid-migration.

## Meanwhile on moot (v1, untouched by me)

The test migration ran through the night. By 05:00, 22 zones had pushed their `test-migration-<zone>`
feature to exchange (from General). The settled-by-spec ledger (`team-moot/team/settled.md`) has 7
entries, so coordinators are using the new question flow.

## Still waiting on you from yesterday

- forge's cleanup: everything is bundled, and the unlanded-commit list is
  `codeteam/saved/forge-unlanded-commits-2026-10-24.md`. Delete as planned, or have Designer-Forge
  check the 08-06 branch first?
- fulcrum's first work (I suggested a test baseline like moot's).
- The Rust build cache size limit (200 GB now).
