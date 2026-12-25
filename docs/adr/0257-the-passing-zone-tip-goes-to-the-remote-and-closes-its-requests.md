# 0257: The passing zone tip goes to the remote, then its requests close

- **Status:** accepted. Amendment 1 settled when the folder goes (the close) and the canonical branch name
  (`zone/<line>/<zone>`). Land's hotfix-join-keeps-folder (f75501ed1) makes the 1.x join keep the folder; ADR 0262
  brings the rest of the spec in line.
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

## Amendment 1 (2026-12-25): the folder goes at the close; the canonical branch; protected refs

- **Who decided:** Bob, through creator. #52208: "Unit pass -> immediately commit into zone -> zone tests pass ->
  push zone to GitHub and read back SHA -> immediately close and remove checkout and all local work-order data. NEVER
  wait for broader integration or grouping. Never discard unique work." #52217: "Merge to zone is the completed work
  ... Use GitHub codedaptive/dan zone/1.x/<zone> to avoid 2.x collisions. Ensure branch audits and sweeps protect
  authorized zone branches across teams." These answer Q-dan-release-point and settle the canonical name.
- **What changed in the spec:**
  - **§5 step 4:** the join keeps the folder. The folder, its build output, its index copy, its scratch and every
    other local request file go at the close, in the same step. Only the record stays. This replaces ADR 0158's
    removal in the join's own step. A failed removal exits 6 at the close, as it did at the join.
  - **§5 step 6:** the order is written out. The canonical branch is `zone/<line>/<zone>`. When a replay refuses the
    fast-forward, the replayed tip goes to `zone-replay/<line>/<zone>/<base>`, a ref nothing rewrites, and closes
    requests the same way. Both prefixes are protected from Wuji's tidy-up, the cron sweep and branch audits. A
    folder holding work the pushed tip lacks is kept and named.
  - **§9 step 4:** a joined folder still never holds its zone's move.
  - **§5 step 6, the close:** on a ccjin team, the test evidence is in the zone's database only (creator #52209:
    "ccjin evidence in zone DB only"; added on Director-Dan #52233 and #52256). That is ccjin's database for the
    zone's repository, read with `ccjin proven <commit>`. The request's record names the commits and copies no Jin
    result, so there is never a second copy in `land/wo` or in the folder.
- **Still open with Bob:**
  - Q-dan-zone-replay-canonical: how `zone/<line>/<zone>` follows a replay without a force push. Until he answers,
    it stays at its last fast-forward tip.
  - Q-dan-set-zit-wait: whether "no other zone wait" ends §17's partner wait. Answered by amendment 2.
- **Why the base-named branch went (amendment 1):** creator named the canonical branch. The `zone-replay` prefix keeps
  creator #52198's fresh immutable refs. A different prefix is needed because git cannot hold a branch and a branch
  below it of the same name.

## Amendment 2 (2026-12-25): a set waits only on a compile dependency

- **Who decided:** Bob, through creator. #52217: "each zone stands alone, including in monorepos ... No other zone,
  grouping, squash or integration wait". #52266: "No administrative partner waits per Bob. Genuine compile
  dependencies are priority one." These answer Q-dan-set-zit-wait.
- **What changed in the spec:**
  - **§17 step 1, new bullet "Only a compile dependency":** a set names a partner only when the member's change does
    not compile or pass its tests without that partner's change. No set groups work or orders landings, and no zone
    waits on another for any other reason. An open set's dependency is the team's first priority.
  - **§5 step 6:** a set member's run waits for its partners only for that reason.
- **Why sets stay:** §17 was already for "a change that compiles only together with another zone's change". Bob's
  words end waits that are not that, and make clearing a real one the first priority. Running a member alone would
  only fail its tests, as Moot's LocusKit did without PersistenceKit.

## Amendment 3 (2026-12-25): the reader and the record (Coord-land #52348)

- **Who decided:** the designer, on Coord-land #52348.
- **What changed in §5 step 6:**
  - The push reads the checkpoint remote through §32 step 2's one `heads_remote` reader. `save_push` gates request
    checkpoints only.
  - A local path or `file://` remote writes `zone-push-no-remote` (owner creator) and closes nothing. A test injects its
    bare remote through the reader's interface.
  - The close retires the request record (`<request>.retired.json`), carrying the closed fields.
- **Why:**
  - A closed record left at `<request>.json` would read as a live request to every reader that lists open ones.
  - A separate closed state would duplicate retire (house rule 1).
  - The earlier "keeps `<request>.json`" was loose wording, not a choice.

## Amendment 4 (2026-12-25): the Jin evidence store, named plainly

- **Who decided:** the designer, on creator #53199 ("Jin 12.1 uses one machine-local repository DB shared by its
  zones, work orders retain no evidence. Confirm design uses this existing store.").
- **What changes.** In §5 step 6, "the zone's database" now reads as what it always meant: ccjin's one
  machine-local database for the repository, shared by all its zones and request folders, which answers `ccjin
  proven <commit>`. Dan keeps no Jin store of its own, per zone or per request. The rule is unchanged, and the land/wo
  record still copies no Jin result.
- **Why.** Creator #52209's "zone DB" could be read as one database per zone, and a builder could make one. Jin
  12.1 has a single store per repository, so the spec names that store and nothing else.
- **Numbering.** The amendment on how `zone/<line>/<zone>` follows a replay, which waits on Bob
  (Q-dan-zone-replay-canonical), will be amendment 5.

## Amendment 5 (2026-12-25): the zone branch stays fast-forward, and four closure boundaries

- **Who decided:** Bob, relayed by creator #54966 ("Bob already settled closure"), on Kong's four boundary questions
  about land's hotfix-cleanup-deployed (f0b33c404) through Orc-Dan #54969. It answers Q-dan-zone-replay-canonical
  with option (c), not the designer's pick (a).
- **What changed in §5 steps 5 and 6:**
  1. `zone/<line>/<zone>` does not follow a replay. It stays at its last fast-forward tip, and replayed tips live only
     under `zone-replay/` refs. No force push, no lease.
  2. A request closes only when its joined commit is in the pushed tip's history. A patch-equal commit does not
     close it.
  3. A passing ZIT record stays a pass when the push, read-back, close or removal after it fails. That failure is
     reported on its own, with a nonzero exit and the next step, and the folders stay until verified.
  4. A folder is removed only when its checkout is clean and its HEAD is in the tip's history. An ended folder whose
     commits are only patch-equal elsewhere (step 5) is removed only when its checkout is clean and the carrying ref
     holds every path the commits change.
- **Why.** Bob's words: "Preserve current fast-forward zone and separate replay refs, no force", "A passing test
  result stays a pass", and "Patch equivalence alone cannot demonstrate the complete work survived: verify full
  landed changes including paths and a clean checkout". The close was already immediate on a passing ZIT and a
  verified push, with no integration wait, so that part needed no change.
- **Options not taken.** (a) moving the zone branch with a lease after keeping the old tip is a force push, which Bob
  rules out. (b) merging develop into zones changes every zone move and squash.
