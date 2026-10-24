# Work order for Backporter: make GitHub and the machine match, with no leftover branches

From Bob, 2026-10-23. Written up by the session running the moot build rebuild
(`~/devlop/codeteam/scratchpad/BUILD-REBUILD.md`).

**You know the release lines and GitHub better than we do.** If anything here is wrong,
or would lose something that matters (a release, a CE sync, a tag, a branch CE or a
customer depends on), stop before deleting anything and tell Bob what and why. Intervening
is the point of giving this to you.

## The rule (Bob)

GitHub mirrors the machine at all times, and there are no leftover branches when work is
done. When all code changes are idle, the only branches allowed, here and on GitHub, are:

- `stable/1.0.x` and `develop/1.1.x`
- team-moot's permanent branches: `exchange`, `integration`, and the 40 `lane/<lane>`
  branches (one per lane in `~/devlop/team-moot/team/team.json`)
- work in progress. Right now there is none: every team is halted (a `HALTED` file in each
  `~/devlop/team-*/team/`) for the build rebuild, and all lane and request worktrees have
  been removed.

Two more are kept because live checkouts use them: `pin/aimodel` and `pin/bench` (team-aimodel's
and team-bench's pinned copies of moot, at `~/devlop/team-*/moot/mootx01-ee-integration-pin`).
If you think they should not exist, say so; do not delete a branch a worktree has checked out.

## The repo

- Local: `~/devlop/.repos/mootx01-ee.git` (bare; all moot worktrees hang off it).
- GitHub: remote `origin` = `github-codedaptive:codedaptive/mootx01-ee.git`.
- The `ce` remote (`~/devlop/.repos/mootx01-ce.git`) is out of scope. Do not touch it.

## The lists (made 2026-10-23 ~19:00 CDT, in this folder)

`~/devlop/codeteam/scratchpad/rebuild/branch-cleanup/`

| File | What |
|---|---|
| `keep.txt` | the 46 branches the rule keeps |
| `delete-local.txt` | 456 local branches to delete |
| `delete-github.txt` | 24 GitHub branches to delete |
| `github-only.txt` | the 5 branches that exist only on GitHub (inside the 24) |
| `refs-2026-10-23.txt` | every branch and its commit, local and GitHub, at that moment |

Another session may have been deleting local branches since. So do not trust the lists
blindly: recompute "everything not in keep.txt", and use the lists to see what changed.

What the 456 local deletions are: 199 `worktree-agent-*` (request leads, all finished),
181 `snap/*` (85 from the 10-22 halt, 96 from tonight's rebuild snapshot: un-landed work
of the removed worktrees, kept for later cherry-picking; they go into the bundle below,
not lost), 26 `unit/*`, 26 `stream/*` (pre-codeteam wave branches), and 24 more
(`hold`, `seed`, `backup`, `fix`, `bundle`, `kgf`, `gauntlet`, `fact-filter`), plus one
empty `build-fix` the rebuild session created by mistake.

The 24 GitHub deletions: the 5 GitHub-only branches (Bob checked them: `unit/mootx01/comment-trim`
and `unit/Mootx01-App/comment-trim` abandoned 10-15; `wip/mootai-wire-in-w2` superseded;
`kgf/p2-llmlingua-ne` landed as 5a1c887205; `unit/AriaMcpKit/score-facts` landed 10-14),
`kgf/p1-data`, `unit/Mootx01-App/app-readme-spec-link`, and 17 `unit/tooling/*` branches.

## Steps

### 1. Safety net (before any deletion)

```bash
cd ~/devlop/.repos/mootx01-ee.git
git config gc.auto 0                    # no gc while this runs: deleted commits stay restorable
git fetch origin 'refs/heads/*:refs/remotes/origin/*'
# bring the 5 GitHub-only branches home so the bundle has them
while read b; do git branch "$b" "origin/$b"; done < ~/devlop/codeteam/scratchpad/rebuild/branch-cleanup/github-only.txt
git for-each-ref --format='%(objectname) %(refname)' > ~/devlop/codeteam/saved/refs-before-branch-cleanup-2026-10-23.txt
# one bundle with every branch about to go (only what the kept branches do not already hold)
git bundle create ~/devlop/codeteam/saved/branches-before-cleanup-2026-10-23.bundle \
  $(comm -23 <(git for-each-ref --format='%(refname:short)' refs/heads | sort) \
             <(sort ~/devlop/codeteam/scratchpad/rebuild/branch-cleanup/keep.txt) | sed 's#^#refs/heads/#') \
  --not $(sed 's#^#refs/heads/#' ~/devlop/codeteam/scratchpad/rebuild/branch-cleanup/keep.txt)
git bundle verify ~/devlop/codeteam/saved/branches-before-cleanup-2026-10-23.bundle
git bundle list-heads ~/devlop/codeteam/saved/branches-before-cleanup-2026-10-23.bundle | wc -l
```

The bundle lists a branch only when it holds commits the kept branches do not; a branch whose
commits are all already in a kept branch is left out (nothing of it is lost). Every name and
commit, those included, is in `refs-before-branch-cleanup-2026-10-23.txt`: one of those comes
back with `git branch <name> <commit>`. So the check is: every deleted branch is either in
the bundle or has its commit reachable from a kept branch.

Restoring any one later: `git fetch <bundle> 'refs/heads/<name>:refs/heads/<name>'`.
Restoring the snapshots: `git fetch <bundle> 'refs/heads/snap/*:refs/heads/snap/*'`.

### 2. Bring the kept branches level (all fast-forward; no force push anywhere)

Checked at ~19:00: nothing has diverged.

- `stable/1.0.x`: GitHub is 2 commits ahead (1ea9e910eb, 2026-07-30, "adopt CE stable/1.0.x —
  v1.0.37 security release", and aebc653819). The machine takes GitHub's: `git branch -f stable/1.0.x origin/stable/1.0.x`
  after confirming `git merge-base --is-ancestor stable/1.0.x origin/stable/1.0.x`.
- `develop/1.1.x`: the machine is 3 commits ahead (Nagatha's promotes; set G was promoted
  08:09 as 001b3bbe01). Push it, which is your normal ship of develop: you decide whether
  it is ready to go out, as always (leak gate etc.). If it is not, leave it and tell Bob.
- 13 lane branches are ahead locally, none behind: `lane/AriaLexiconLib` (111), `AriaMcpKit` (1),
  `ConvergenceKit` (5), `EstateEncryption` (2), `GeniusLocusKit` (4), `LocusKit` (54),
  `NeuronKit` (4), `PersistenceKit` (2), `QueueKit` (295), `SubstrateLib` (2), `SynapseKit` (123),
  `VaultKit` (2), `mootx01` (3). Push them as they are.
- `pin/aimodel`, `pin/bench`: not on GitHub; push them (or tell Bob why not).

Re-check each with `git rev-list --left-right --count <b>...origin/<b>` just before; if any
has diverged (both sides non-zero), stop and tell Bob.

### 3. Delete

```bash
# local: everything not in keep.txt (git refuses a branch a worktree has checked out; that is a stop, not a force)
comm -23 <(git for-each-ref --format='%(refname:short)' refs/heads | sort) \
         <(sort ~/devlop/codeteam/scratchpad/rebuild/branch-cleanup/keep.txt) | xargs -n 50 git branch -D
# GitHub: everything not in keep.txt
git ls-remote --heads origin | sed 's#.*refs/heads/##' | sort | comm -23 - <(sort ~/devlop/codeteam/scratchpad/rebuild/branch-cleanup/keep.txt) \
  | sed 's#^#:refs/heads/#' | xargs -n 20 git push origin
git fetch --prune origin
```

### 4. Check, then report

- `git for-each-ref refs/heads | wc -l` = 46, and the names equal `keep.txt`.
- `git ls-remote --heads origin` gives the same 46 names, each at the same commit as the local branch.
- The bundle verifies, and every deleted branch is either in it or reachable from a kept
  branch; the 96 `snap/rebuild-20261023/*` must all be in it (21 of them hold uncommitted
  work that exists nowhere else).
- `git worktree list` is unchanged (8 entries: the repo, exchange, integration, design
  develop/1.1.x, portstage/ee-tip, aimodel's pin and throwaway, bench's pin).
- `git config --unset gc.auto` only after Bob has seen the report.

Report to Bob: the counts, anything you did differently and why, and anything you think
should keep happening differently (for example, release branches or tags we did not
account for).

## Why it piled up, and what changes (for your information)

codeteam never deleted a feature's branches when its work landed, and request leads leave a
`worktree-agent-*` branch each. Before the team relaunches, codeteam will delete a feature's
branches, here and on GitHub, when its work lands, so this stays clean on its own. That fix is
tracked in BUILD-REBUILD.md.
