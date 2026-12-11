# 0092: A ccwuji squash is named by its Wuji-Change-Id; Kong's fold waits on a seventh Wuji verb

- **Date:** 2026-12-07
- **Who decided:** the designer, from the documents below. Coord-runtime found the gap while rendering role text for
  ccwuji (#26069).
- **What changed in the spec:**
  - SPEC v5.5 §11, "A team whose history is `ccwuji`", two new bullets:
    - "A squash's change ID": a squash's change ID is its `Wuji-Change-Id` trailer value, and `ccwuji rereview`
      replaces `jj interdiff`.
    - "Kong's fold": the fix goes into the squash on its own, and the fold waits on a Wuji verb.
  - §11 step 1: the release the move waits for carries seven verbs, not six. The seventh is Kong's fold (Orc-Mortar
    #26079, corrected in #26081). §19 step 2 needs the same verb.
- **Why:**
  - **The change ID.** §7 needs a name that survives edits while the commit ID changes. Wuji's `Wuji-Change-Id`
    does exactly that: it is kept on every remake while the squash is out, and the zone's next squash after a withdraw
    or a publish gets a new one (Wuji SPEC-land 01, "Change ID"). codeteam's mr path already records it
    (`share/codeteam_jj_rework.py`, `_mr_rework`).
  - **Not absorb.** Coord-runtime suggested `ccwuji absorb` for the fold. Absorb folds a request folder's unsaved
    edits into that request's own commits (§4 step 4). A Wuji squash is a ref that Wuji remakes from the zone, not a
    request's commit.
  - **Not a plain remake.** `ccwuji squash <zone>` takes the zone's whole tip, which would carry two kinds of work
    into an approved squash:
    - work joined since the squash, which Kong has not seen;
    - work that may not have passed G4.
    `jj squash --from <fix> --into <squash>` leaves both out. `ccwuji commit-files` refuses request folders. Under
    creator #25933 ("Wuji builds it first"), the missing verb goes to Wuji, so §7 step 3 stands as it is.
  - **How often.** Kong's transcripts held 49 approvals with a fix out of 2,167 on 12-07 (mostly temperare's). It is
    rare, but needed whenever a zone has joined work since its squash.
  - **The freeze limit holds** (creator #25410 (4)). No check is weaker.
- **Not chosen:**
  - **Remake from the zone's tip and let the extra work void the approval.** That would change §7 step 3's promise
    that the approval holds through the fold, which is Bob's spec to change. It would also put work that has not
    passed G4 into a squash.
  - **Hold joins while a fix waits to be folded.** It stops other requests, and §4 step 2 lets requests run and join
    freely.
- **Later on 12-07: Wuji's verb** (Orc-Mortar #26099; Wuji ADR 0050, SPEC-land 12). Wuji answered with
  `ccwuji squash <zone> --fix <request>`, and `--without <request>...` for §19. §11's "Kong's fold" now names it in
  three steps:
  1. the fix's request joins the zone, with no G1 and no G4;
  2. `--fix` remakes the squash, with the same `Wuji-Change-Id`;
  3. G6 keeps the approval through `ccwuji rereview` and records it for the new commit.
  Three points come from Wuji's design:
  - A fix is named by its request, since a fix folder can save more than once. So Kong's `--with-fix` names the
    request.
  - The fix must have joined the zone first. That is also how the zone's next squash keeps it.
  - Wuji carries no evidence over, because it binds each record to one commit. Keeping the approval stays codeteam's
    call, made from the commits, as §7 step 3 has it.

Note, 2026-12-09 (Coord-land #29145, for land's m7-kong-fold): §11 "Kong's fold" now says what `--with-fix` records
beside the approval: the fix request's name, its tip commit, and the fix's diff from the request folder's start
commit to that tip. That diff is "that fix" in §7 step 3, the fix Kong re-read, without the zone work joined since the
squash. The fold keeps the approval only when `ccwuji rereview <reviewed> <new>` shows exactly that diff. A save to the
fix folder after the approval is not in it, so carrying one voids the approval, as §7 step 3 already had it.

Note, 2026-12-09 (Coord-land #29342, from land's m7-kong-fold; Kong's severity 1 and the change reviewer both named it
the designer's): two corrections to §11 "Kong's fold". The first replaces the rereview sentence in the note above.
- **What the keep compares.** `ccwuji rereview`'s lines are a range-diff of the two commits' patches, commit message
  included (Wuji SPEC-land 02), so they never equal the fix's diff as text. Step 3 now compares
  `git diff <approved> <new>` with the recorded fix, byte for byte, as land built it. Rereview answers only whether a
  patch is unchanged (its `same_patch`). A plain `git diff` from the reviewed commit cannot see past a move, which
  brings origin's new commits into the tree, and §7 step 4 keeps the approval through a move. So two points keep it:
  - the diff starts at the commit the approval names, which an unchanged move re-records, so a move before the fold
    keeps the approval;
  - the fold re-records the approval at once, so a move after the fold is an unchanged move.
  Land's code compares from the reviewed commit and re-records only at G6 or a move, so either move voids the approval
  as built. That is a fix-forward for land. No check is weaker: a void only sends the squash back to Kong.
- **No wait for open folders.** §7 step 3's "waits until no request folder is open on the squash" came from jj, whose
  fold rewrote the commits the folders sat on. Under ccwuji no folder is built on the squash. `ccwuji squash --fix`
  leaves the zone's tree unchanged and replays each open folder at its next join (Wuji SPEC-land 12), so a folder open
  during the fold joins as it would after the fix's own join, with G1 again when its join moved (§5 step 2). Land's
  fold refuses, exit 3, while any other request folder of the zone is open. Under ccwuji that refusal guards nothing,
  and it holds an approved squash until the zone has no other folder open, so it goes.
- **Not chosen:**
  - **Keep the refusal and say "of the zone" (land's pick).** It would write into the spec a wait that protects
    nothing.
  - **Compare rereview's text with its message lines removed.** It ties codeteam to the layout of Wuji's output.

Note, 2026-12-09, later (Coord-land #29396, from land's kong-fold-keep):
- **What "the same diff" means.** Read byte for byte, the earlier note voided an approval whose fix was unchanged
  whenever lines above it in its file had moved. A move brings origin's lines, and zone work joined before the fix
  folder was cut sits under the folder's start but not in the squash. Either shifts the hunk headers' line numbers,
  and any other change to the file changes the blob hashes on the `index` lines. §11 step 3 now compares the two
  diffs without their `index` lines and without the line numbers in their hunk headers. What must match, byte for
  byte, is the files, and in each hunk the changed lines and their context. That is what `jj interdiff` kept under
  §7 step 3, so the keep is no wider than the spec always meant. A change inside a hunk's context still voids the
  approval. Land asked to drop only the line numbers. The `index` lines go too, since without that a change anywhere
  else in the file would still void it.
- **§7 steps 3 and 4 caught up with §11.** The fold is `codeteam-land fold <zone> --fix <request>`. It waits for no
  other request folder, and it re-records the approval at once. A moved squash keeps its approval when
  `ccwuji rereview` finds its patch unchanged against the approved commit, and a review after findings reads
  `ccwuji rereview` in place of `jj interdiff`. Every team is on ccwuji (milestone 7, done on 12-09), so §7 drops
  jj's fold and interdiff wording at these points.
- **Not chosen: `git patch-id`.** By default it ignores whitespace as well as line numbers, and whitespace can be
  code (Python's indentation). `--verbatim` keeps whitespace, but naming which lines must match, as step 3 now does,
  is plainer than a hash, and land's code already compares the text.
