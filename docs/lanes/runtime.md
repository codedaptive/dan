# runtime lane

Runtime: bin/codeteam (v1: init, tiers, unit, squash, push-up, accept, promote, the sweeps and patrol) with its bin/land_v55/session package, the role templates in roles/, and the session tools (codeteam-rt, codeteam-statusline, watch-agent, codeteam-question, codeteam-continue, codeteam-check-team, codeteam-own, codeteam-type-all, codeteam-check-manifests, codeteam-seed-index).
The lane owns those, tests/run.sh (its suite) and its tests in tests/runtime. README.md and docs/ are the orchestrator's. Its path is "." (the whole repo), as every lane's is; each lane owns named paths.

## Push-up walls (R-3)

`codeteam push-up` checks every path the push changes before it writes anything, and passes the team's manifest to `dan.program.walls.load_walls` for `orchestrator_owns`. The paths run from the merge base of the lane branch and the target (exchange; base for a lab team) to the commit pushed. A rename counts by both names, and a deletion counts. Each path goes through `refused_by` in `dan.paths.walls`, the same rule zone-guard.py uses. See [the zone interface](../../zone/docs/SPEC.md#lane-edit-rules-in-danpathswalls).

- Paths compare exactly as git records them. `V2/x` is not inside `v2`.
- A case-only match of another lane's area is refused.
- The runtime lane has path "." like every lane, so `dan.paths.walls` treats it as walled. It may change any path outside the other lanes' areas, not only its owns list. The other areas are the owns of the seven other lanes (land, zonetool, buildq, loop, deck, hooks and shared). A change there is refused, and so is a reference doc in docs/reference, docs/internal/reference or docs/_public/reference named for another lane (by its zone name, or by a stem in zone/zone-docs.json): it is that lane's, or the orchestrator's when no lane has the zone (S-7). A path the manifest's `orchestrator_owns` lists is refused for every lane, the runtime lane included, naming the orchestrator (S-8).
- One refused path stops the whole push. Nothing moves. The refusal lists each path with its owner: a lane, or the orchestrator.
- There is no override flag. `--untested` does not skip the check.
- The remedy is one NOTE to the orchestrator that names the files (global rule 3). The owning lane or the orchestrator makes the change.

## The orc zone's guard (R-41)

- The orc zone is the orchestrator's session (CODETEAM_SESSION `orc`, a manifest, no CODETEAM_SWT: `ORC_ZONE` in share/claude-hooks/zone-guard.py), and agents it starts inherit that environment, so they are refused too: a write inside a code package folder of any lane, or on a folder holding one (edits; shell writes such as redirects, tee, sed -i, cp, mv, rm and touch; git rm, mv, restore and checkout; git clean other than a dry run, reset --hard/--merge/--keep and stash pop/apply in a tree holding one) is refused with the lane that should own it (share/claude-hooks/orc_package_refusal.py), paths resolving from the cwd or `-C`, while root files, docs, manifests and scripts stay the orc's; accepted limits (S-43, S-44): interpreter writes (python -c, perl -e), a folder from a variable (`cd $VAR`, `-C "$VAR"`), xargs and find -exec, git aliases, exclude pathspecs, and git merge and add (S-43), and git's --git-dir/--work-tree and GIT_DIR/GIT_WORK_TREE are not read for the pathspecs of git rm, mv, restore and checkout (clean, reset and stash read them when set on the command), while an `export`ed GIT_DIR is never seen.
- Every session codeteam starts (the orc, designers, Kong and every lane) is held to the package-manager rule in
  share/claude-hooks/zone_guard/check_package_manager.py: pnpm, pnpx, npm, npx, yarn, yarnpkg, bun, bunx and corepack
  are refused for a global install, for a project root (the nearest package.json or pnpm-workspace.yaml) that is not
  found or is outside the session's walls, or a workspace outside them, and `corepack enable` is refused unless its
  --install-directory is inside them; the walls are a lane's zone, or for a session with no lane worktree (the orc, a
  designer, Kong) a git worktree under ~/devlop or ~/dev_docs (share/claude-hooks/zone_guard/inside_walls.py).

## Branch audit: sweep due

Under [land] v55, `branch-audit` and the patrol (`branch_leftovers`, bin/land_v55/session/api_resume/branch_leftovers.py) list as "sweep due" each GitHub backup `refs/backup/req/<zone>/rwt-<request>` that is finished and was first published from 0 to under 60 minutes ago.

- Finished: `v55_req_finished` (the request is named in the wos of a published row of its zone, with no live record and no folder wo/<zone>/<request>).
- First published: the earliest "time" of the rows of its zone in land/v55-published.jsonl that name the request (`published_times`).
- The loop's hourly backup job runs `sweep-branches` after its push, and that deletes a finished request's backup from GitHub. The loop passes the team’s manifest to the sweep even when there is nothing to push (`lib/dan/scheduler/runtime_backup.py` and `lib/dan/program/mirror.py`).
- A sweep-due backup is not "on GitHub, not allowed": it makes no exit 1 in `branch-audit` and raises no BRANCHES patrol line. `branch-audit` prints it under "sweep due".
- A finished request backup outside that time window, including one with a missing or invalid publish time, is not listed as a remote leftover.
- Without v55 the list is empty.
- Zone branches are compared with their `refs/backup/zone/*` mirrors even when a keep or allow rule matches. An existing mirror at a different commit is reported as "backup behind", including after a rewrite. Main and candidate are not reported as unmirrored.
- Under v55, after a successful mirror run, a local `zone/`, `zone-replay/` or `checkpoint/` head without its backup copy is listed as unmirrored.
- Patrol and `branch-audit` name the effective heads remote rather than assuming GitHub. Patrol uses `checkpoint_remote_reason` to determine whether the configured heads remote is available; when it is not, including local-only mode, patrol says `(here)`. With no heads remote, the audit omits the remote count and uses `the remote` in list titles.
- If a Git inventory read fails, `branch-audit` reports the failed command and exits 2. A malformed manifest branch line or candidate also gives one fault line and exit 2. A failed merge-base query leaves ancestry unavailable.

## Activity probes

Patrol activity reads run `git log`, `git status` and `lsof` with a 10-second timeout per call. When a Git activity read times out or fails to start, it reports unknown activity: the last-activity time reads as now and a bounced request stays held. When the `lsof` read times out or fails to start, the process-working-directory list is unknown; all worktrees are treated as potentially occupied for that round, without another `lsof` call. A refresh or new round clears that unknown state.

## Fact read-back

When filing a MOOT fact returns its ID but the subsequent read-back fails, the failure retains the filed ID and says the outcome is unknown.

## Patrol landing probe

Patrol saves its start time before collecting findings; a failure to save is logged and does not stop the round. The landing-process list comes from `ps -axo command=` with a 10-second timeout. After a timeout, patrol backs off for one hour. It records a surviving child even when the process error has no timeout and does not start another `ps` while that child remains alive. A failure to save landing state is logged with the fields and error. If the landing list is unknown, patrol logs that fact and does not emit STALLED WORK ORDER lines for the round.

## Backup sweep output

The loop scrubs credentials from each nonempty line of `sweep-branches` output before logging it, including output captured from a failed or killed child.

## Plan check

`plan-check` checks changed paths in saved commits from the selected cut base to HEAD. Unsaved changes to tracked files and untracked files are not included.
