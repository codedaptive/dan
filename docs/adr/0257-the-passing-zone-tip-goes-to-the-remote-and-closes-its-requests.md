# 0257: The passing zone tip goes to the remote, then its requests close

- **Status:** accepted. When the folder goes is still open with Bob (Q-dan-release-point), so §5 step 4 is unchanged.
  The remote branch name is interim until the canonical one is settled.
- **Date:** 2026-12-25
- **Who decided:** Bob, through creator: "Bob's immediate directive for every lane: commit completed work into its
  zone, push the zone commit to the project's GitHub zone branch, verify the remote commit and zone tests ... Never
  wait for combined integration, squash, release or a cleanup sweep ... No force push or main/tag changes" (00:43,
  general.log:31990). Then creator #52162 and #52198: "After replays use fresh immutable checkpoint refs for
  conflicting tips pending canonical naming decision, never overwrite history." Creator #52199 withdrew #52198's
  reading that the checkout must outlive the join, and nothing else. The designer set the branch name, the
  one-pusher rule and the retry verb.

## What changed in the spec

- **§5 step 3:** "No push" is replaced. The zone's tip goes to the remote when its ZITs pass.
- **§5 new step 6:**
  - When `zit` passes, the tool pushes the zone tip to `zone/<line>/<zone>/<base>` on the checkpoint remote and
    reads it back.
  - The push is a plain fast-forward. A replay after a zone move goes to a new branch, and no remote branch is
    rewritten or deleted.
  - A matching read-back closes every request the tip contains, with the evidence kept in its record.
  - A failure writes one `zone-push-<outcome>` fault line naming the owner and git's reason, and closes nothing.
    `codeteam-land <manifest> zone-push <zone>` retries it on a standing pass, with no test run.
- **§32 step 3:** two lines change. "The zone branch is never pushed" becomes "pushed when its ZITs pass, never at the
  squash". A joined request's work reaches the remote with its zone.

## Why

- **Bob's directive.** He wants done to mean on the zone, tested there and on the remote, with nothing waiting for
  integration or a sweep.
- **The tool pushes, once per passing run.** Then there is no duplicate push, as the directive says, and no agent is
  told (§5 step 4's own rule). The lane guard keeps refusing a lane's push of its zone ref.
- **The base in the name.** Every publish replays each zone onto the new develop, so the earlier remote tip is no
  longer an ancestor. A branch per base lets each replay land as a plain push without overwriting history. It also
  avoids git's rule that `zone/1.x/land` and `zone/1.x/land/<x>` cannot both exist.
- **The line in the name.** Several lines (dan-1x and others) share dan.git, and a zone name alone would collide.
- **A retry that runs no test.** The tip's ZIT pass already stands, and §1 principle 7 forbids running it again only
  to push.

## Options not taken

- **A leased push that replaces Dan's own last push** (the designer's first pick on Q-dan-zone-push). Bob's "never
  overwrite history" rules it out.
- **Fast-forward to one branch per zone only.** Each zone's remote branch would then stop at its first publish.
- **The coordinator pushes by hand.** That means a push per coordinator and a guard exception for lanes. The tool's
  push needs neither. Until land builds step 6, each team's orchestrator pushes by hand, under this same name.
