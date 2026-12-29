"""codeteam-land: check, review, squash and land zones' work, and validate what is published.

An approved squash lands on integration in the team's integration folder, and Nagatha's verdict publishes it to base or
sends it back to its zone (a comment-only squash is published with no verdict). Every zone then moves onto the new base,
and validation tests the base's tip. When a publish changes a checkout of codeteam's tools (this one, or a fork other
teams run), it restarts the loops and requests exits between whole jobs from the runners that
run its changed programs, wherever their manifests live. A pending build-queue restart is done at once by the next
runner tick that sees it, since the build queue's runner adopts running jobs (D584); it restarts the installed launchd
agents that run this checkout's build queue on the queue's folder, not a fixed label.

  codeteam-land MANIFEST wo-cut ZONE WO          a request folder from the zone's folder
               [--paths P ...]               holding P plus the zone's owned test paths (its owns entries with a
                                             `tests` path part), the zone's deps' paths, [land] root_files, the
                                             conftest.py files above them (default: the zone folder's paths; orc:
                                             the whole tree)
               [--goal G] [--done D]         kept as given in the request's record (both needed
                                             unless --staff-as-orc or its live record, or with none its retired
                                             one, holds both)
               [--with ZONE|ZONE/REQUEST ...]  on a merge of the zone's tip with each partner's
                                             side; exit 3, making nothing, when a partner conflicts
  codeteam-land MANIFEST wo-cut --attempt-of PREDECESSOR [[ZONE] SUCCESSOR]   the saved successor of a rejected
                                             request, cut once from its zone's folder with its goal, parent and
                                             dependencies; a referred one needs the designer's authorization; a
                                             repeat of a finished cut names SUCCESSOR and reopens nothing (exit 1:
                                             the rejection history or the feature policy refused it; 2: an
                                             ordinary-cut flag given; 3: bad-id or a feature refusal; 5: not
                                             authorized, or another zone, successor or work order)
  codeteam-land MANIFEST wo-cut P              a feature's parent order, which gets no folder (--goal and --done)
  codeteam-land MANIFEST wo-cut WO --parent P --group ZONE [--depends-on WO ...]   a feature child, on a merge of
                                             its zone's tip with each producer's side only (exit 2: arguments that
                                             fit no form; 3: record-exists (WO is already a feature's
                                             order), id-clash (it differs from one only in case), bad-dependency (no
                                             sibling, withdrawn or a cycle), side-unavailable (a producer with no
                                             commit ccwuji can merge) or group-taken (P already has a child in ZONE
                                             that is not withdrawn); 4: not-found, no open feature P)
  codeteam-land MANIFEST wo-withdraw WO --reason TEXT   take a child that is cut or joined out of its feature;
                                             its folder stays (exit 3: transition-not-allowed; 4: not-found)
  codeteam-land MANIFEST add-dependency WO --depends-on WO --at T --actor X [--evidence E]   give a child one more
                                             producer, without a recut; one it names already is unchanged (exit 3:
                                             bad-dependency, transition-not-allowed, bad-id, bad-time or
                                             evidence-missing; 4: not-found)
  codeteam-land MANIFEST set NAME ZONE:WO ZONE:WO ... | set NAME --end   name a landing set (at least
                                             two members in distinct zones, each in no other set; exit 2
                                             otherwise); members get their partners at their cut (wo-cut --with);
                                             --end ends it, releasing its zones' requests, held ones too, from
                                             their partners (already ended is a success; exit 2: members given;
                                             exit 3 when a release conflicts: that request keeps its partners,
                                             the set still ends)
  codeteam-land MANIFEST folder-remove WO [--force] [--drop --reason TEXT]   remove a request folder
                                             and retire its record; commits the zone's ref on [land] zone_remote
                                             does not hold are first pushed to a new checkpoint/2.x/<zone>/ ref
                                             there and read back (exit 1, the folder kept: zone_remote not set, or
                                             the push or its read-back failed); --drop removes a folder whose work
                                             never joined; --force without --drop first saves uncommitted changes to
                                             <land dir>/discarded/<WO>-<time>.diff and prints its path
  codeteam-land MANIFEST fix-folder CHANGE   Kong's fix folder on the change's current commit
  codeteam-land MANIFEST folder-widen WO --tree PATH [--check]   add to WO's request folder at PATH
                                             the zone's owned test paths, the root_files and deps entries added
                                             since its cut and the conftest.py files above its paths; when it adds
                                             none it prints `<WO>: nothing to widen: checked N paths` (quiet for
                                             a WO with no record; exit 2: WO has no request
                                             folder or PATH is not it); --check writes nothing to the request
                                             folder or its record and exits 0 when nothing is missing
                                             (`<WO>: nothing missing: checked N paths`), 1 when paths are missing
                                             (`<WO>: paths missing: a, b`), 2 as above, 3 when it could not check
                                             (a git or ccwuji failure, a bad config or an OS error; on stderr as
                                             `folder-widen <WO>: <error>`), 5 a refusal while reading the target
  codeteam-land MANIFEST drain-check [--json]   name what still holds the team from its quiet point (SPEC v5.5 §11 step 2); read only; exit 0 nothing open, 3 something open
  codeteam-land MANIFEST layout [--all]         report layout drift on the base and manifest entries with no place;
                                             --all includes untracked files in zone folders
  codeteam-land MANIFEST join WO                 put the request folder's last commit on its zone
                                             (exit 3: no passing tool-check, a tool-check not carried, a
                                             refused Jin gate, a move not compared, a partner refusal, a
                                             changed landing set or a zone move that reaches the request (run
                                             its tests again); 7: the zone kept moving (join again); 2:
                                             conflicted, or its zone paused, or the request or its zone is in
                                             a landing set); a joined folder stays until `zit <zone>` passes
                                             and its zone commit is pushed to the remote and read back
  codeteam-land MANIFEST zit ZONE [--fresh]     the zone's integration tests under its ZIT lock
                                             (exit 2: a landing set holds the zone); --fresh: every check whose
                                             last receipt is not proven runs fresh; a proven receipt answers;
                                             a pass pushes the zone commit to [land] zone_remote, reads it back and
                                             then removes the zone's joined requests it holds (exit 7: not landed,
                                             nothing removed, retried on the next pass)
  codeteam-land MANIFEST squash ZONE [--fixes ID ...] [-m MESSAGE]   squash the zone onto base, or
                                             remake its squash still out from the zone's tip (exit 1: ccwuji
                                             refused it; 2: conflicted, naming its files, or its zone paused,
                                             naming the paused folder and its files);
                                             -m names the first squash, or on a rework replaces its
                                             description; the squash's message carries its members' Doc-Level lines
                                             for the documents it changes, one per document at its highest level (a
                                             rework without -m adds none); --fixes: the open findings and
                                             slow-tests follow-ups it fixes, closed when it publishes (exit 1: not
                                             an open finding or follow-up)
  codeteam-land MANIFEST squash-withdraw ZONE --reason TEXT   take the zone's squash out of
                                             review, retiring its change ID while its work stays on the zone (exit 2:
                                             a blank --reason; 3: the zone's ZIT lock held)
  codeteam-land MANIFEST show CHANGE [--since-approval]   the change's diff, or only what changed
                                             since Kong's last review (approved or sent back)
  codeteam-land MANIFEST approve CHANGE [COMMIT] [--with-fix REQUEST]   record the approval of
                                             CHANGE at COMMIT; with --with-fix, REQUEST is Kong's fix request on top
                                             of the reviewed squash, recorded before it is folded, and land-change
                                             holds CHANGE until it is; without COMMIT, re-record it when nothing
                                             changed since, or only the recorded fix (exit 3: changed)
  codeteam-land MANIFEST fold ZONE --fix REQUEST   join Kong's fix request to the zone, fold it into
                                             the zone's squash (same change ID, new commit), remove its folder and
                                             re-record its approval at the new commit, or ask Kong again when the
                                             fold carried more than the recorded fix (exit 2: the join conflicted,
                                             or its zone paused; 3: a running landing holds the zone, or the zone
                                             moved again; 4: folded, but the zone folder sync after the join
                                             failed; 5: no such zone or fix folder, or unsaved changes in it)
  codeteam-land MANIFEST send-back CHANGE COMMIT --finding WHERE SEVERITY WHAT ...   send Kong's
                                             findings on CHANGE at COMMIT back to its zone and remove its approval;
                                             not for a security finding: under rule 12 it is filed after publish
                                             with `finding <change> --kind security` and holds nothing
  codeteam-land MANIFEST sent-back-drop CHANGE --reason WHY   drop CHANGE's latest sent-back round,
                                             filed in error, so findings --open stops listing it; logs who and why,
                                             and keeps the round, so the approval send-back removed is still owed
  codeteam-land MANIFEST would-merge CHANGE      try CHANGE onto integration and report its conflicts
                                             (exit 2: conflicted); a landing set member's squash is tried with its
                                             partners' squashes, in set order
  codeteam-land MANIFEST land-change [CHANGE] [--all]   land the approved CHANGE on integration and list
                                             what it changes; a comment-only squash is then published at once, with no
                                             verdict (exit 2: conflicted, back to its zone; 3: changed since approved
                                             or a publish refused). No CHANGE, or --all:
                                             land every approved squash, in approval order, as one batch for one
                                             verdict (exit 2: none landed, one conflicted; 3: none landed).
                                             A landing set lands whole, in its order: naming one member lands the
                                             set, or refuses (exit 5) naming the member not approved or held
  codeteam-land MANIFEST land-verdict [CHANGE] pass|fail [--failure TEXT ...]   the verdict on what
                                             waits (CHANGE, when given, must be one of the changes waiting): fail
                                             resets integration and sends each failing squash back to its zone (the
                                             rest of the batch lands again); pass publishes to base and moves every zone onto it
                                             (exit 3: publish refused); a comment-only squash
                                             needs no verdict
  codeteam-land MANIFEST combined-tests-run      run the waiting landing's combined integration test steps side by side
                                             (one after another on a ccjin team) through the build
                                             queue (exit 3: a step failed)
  codeteam-land MANIFEST back-out [--hold CHANGE --because TEXT ...]   take every member off the
                                             landing in flight and put integration back on its base, holding
                                             each --hold squash as land-hold does, after the reset; approvals stand
                                             (exit 5, nothing moved: no landing in flight, its combined integration
                                             tests have started, or a --hold is unknown or no zone's squash out)
  codeteam-land MANIFEST queue                   the held squashes, or `queue empty`
  codeteam-land MANIFEST wo-hold [WO --because WHY | WO --release]  hold a work order on purpose: patrol's
                                             STALLED WORK ORDER skips it
  codeteam-land MANIFEST queue-run [--once]      retry the zone moves still owed, check the guarded refs and, each hour,
                                             clean idle folders, finish ended ones and sweep empty shells
  codeteam-land MANIFEST validate-run [--once]   validate the base's tip
  codeteam-land MANIFEST validate-suite [--only NAME]...  run the repo's integration (RIT) and validation folders,
                                             side by side, or only the named steps (a load-failure rerun: exit 1
                                             when a name matches none)
  codeteam-land MANIFEST host-reserve HOST MINUTES --reason WHY   no new validation run starts on HOST meanwhile (D510)
  codeteam-land MANIFEST host-release HOST      end this team's reservation of HOST
  codeteam-land MANIFEST land-hold CHANGE --because WHY | land-hold CHANGE --release   hold a zone's squash out of every batch,
                                             saying why, or release it
  codeteam-land MANIFEST install-hook            install the union logs and unset codeteam's config hook (Wuji's guard holds the refs)
  codeteam-land MANIFEST ensure-ccwuji           set the repository up for ccwuji once (an entry for runtime's init)
  codeteam-land MANIFEST accept-positions        record integration's and base's current tips as the guarded ones,
                                             first writing the publication rows of the landings base reached and closing their --fixes
  codeteam-land MANIFEST keep-sync BRANCH        fast-forward a branch_keep branch (not the base) to origin's copy
  codeteam-land MANIFEST heads-push             push the last published commit to heads_remote's base branch
                                             again (fast-forward only) and read it back; runs no tests (exit 7:
                                             the push failed or the read-back differs; 5: no heads_remote or
                                             nothing published)
  codeteam-land MANIFEST docs-next             the docs queue's next job as JSON (consecutive jobs on the same files as
                                             one), null when none is pending
  codeteam-land MANIFEST docs-done ID            mark the docs queue done through job ID (exit 5: no job ID)
  codeteam-land MANIFEST docs-review-count     the docs reviews' GOOD and FIX totals ([land] docs_review)
  codeteam-land MANIFEST docs-land WO [--job ID] squash the docs seat's request WO alone and approve it to land; --job: the docs-next job id it follows
                                             at once (exit 5: not a staff-as-orc cut, or withdrawn as not docs-only)
  codeteam-land MANIFEST finding CHANGE --zone Z --where W --severity 1|2|3 --kind K --what TEXT [--belongs B]
                                             a finding on a published change (its ID or a unique prefix),
                                             sent to the zone's coordinator to fix in its next squash; or
                                             finding CHANGE --same-as ID to agree with one already filed
  codeteam-land MANIFEST findings [CHANGE] [--open] [--zone Z] [--json]   the findings, of one change or feature
  codeteam-land MANIFEST findings-count [--zone Z] [--until TIME] [--json]   the findings counted by kind, Reason: and raiser
  codeteam-land MANIFEST tool-check [PATH ...] [--wo WO]   the check slot's cctao check, or [land] check_command, at the
                                             git top, its findings recorded under WO (default: the work order whose
                                             tree it is; in the integration folder, the first squash waiting for a
                                             verdict; else the folder's name) (exit 0: clean, or findings that only
                                             warn: rule, security or covers-nothing; 2: the check could not run; 5:
                                             cctao's engine failed). Run with no PATH
                                             in a request folder with nothing uncommitted, it records its exit and
                                             the folder's tree in checks/WO.jsonl; join needs a passing record on
                                             the request's last commit's tree (else exit 3)
  codeteam-land MANIFEST combined-tests-check ZONE=FOLDER ... the combined integration check over the reached folders: one ZONE_CHECK_CMD run, or make
                                             check when it is empty (exit: the check's)
  codeteam-land MANIFEST reviewed CHANGE         a reviewer after publish has read the published change
  codeteam-land MANIFEST layers --change CHANGE [--json]   the layer violations the published change added

Exit codes: 0 done; 1 command failure; 2 conflict or argument error; 3 check failed or hung, or the work moved and
must be checked again; 5 refused.
State: <root>/land/{queue,reviews,wo}/, landed.log,
land/load-failures.jsonl (validation load failures),
<root>/land/v55-positions.json, v55-stopped.json, v55-landing.json (the landing waiting for its
verdict), v55-sets.json (the landing sets), v55-published.jsonl, v55-stamps.jsonl (the publication docs stamp records),
v55-fixes.json (the findings each squash fixes), v55-fold-sent.json (the conflicted commits last sent to each zone's
coordinator), v55-reviewed.jsonl (reviews after
publish), v55-bisect.jsonl (validation runs of a bisect), v55-moves.json (zones put off to
a later pass, whose move was refused for conflicts or by ccwuji, or whose move failed), jj-config.toml, ccwuji-setup.json,
approvals/<commit_id>.json (a zone's approval, at its squash's commit) and
sent-back/<change_id>.json (findings Kong sent back; a dropped round keeps a `dropped` entry),
withdrawn/<change_id>.json (a withdrawn squash), the bookmarks zone/<zone>, the integration folder
<root>/jj-integration, a publication docs stamp's folder <root>/stamps/<name> while it is cut, the zone folders
<root>/zwt/<zone> and the request folders <root>/wo/<zone>/<wo>, and refs/archive/squash/<change_id> (a withdrawn
squash's last commit).
"""
