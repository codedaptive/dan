# 0136: pull-request mode, for team projects and for contributing upstream

- **Status:** accepted, not built
- **Date:** 2026-12-11
- **Who decided:** Bob, through creator #31461: "a pr-less mode is more efficient for 1 person building a tool as a
  single effort, which is more and more the agentic way, but PRs will exist for a while for team projects".
- **Order:** Bob placed this after the docs pipeline and repeat-check order (creator #31380). No code order is cut
  from it ahead of that order.

## What is to be built
1. **The setting.** `[land] flow` in the team's manifest.
   - `"direct"` is the default. It is today's flow: integrate, `codeteam promote` and `codeteam publish` (SPEC v5.5
     §12).
   - `"pr"` is pull-request mode. Creator sets it, as team setup.
2. **Everything before publish is unchanged.** Requests, joins, squashes, approval, landing, G7, G8 onto `develop`,
   G9 and `codeteam promote` onto `candidate` work as in direct mode.
3. **Publish in pr mode.** `codeteam publish` does not move or push `main`.
   - It pushes `candidate` to a branch of its own on the team's own remote, named for the candidate commit.
   - It then opens a pull request from that branch against the project's `main` on its forge. GitHub is reached
     through `gh`; another forge is added the same way.
   - Its refusals stand. An open security finding on `main..candidate` refuses it before any push (rule 12), as in
     direct mode.
4. **The project reviews and merges.** The project's people and its CI review the pull request and merge it. No agent
   merges it.
5. **The merge is the publish.** The pipeline reads the pull request's state from the forge. Once the pull request is
   merged, the merge counts as the publish, whatever merge method the project uses:
   - the local `main` follows the forge's `main`;
   - the live checkout follows it (SPEC v5.5 §9 step 8);
   - a `docs_hold = "publish"` wait reads it (§26 step 5);
   - everything that follows a publish runs as in direct mode.
6. **Review comments come back as fix-forward orders.** Each review comment on the pull request becomes one
   fix-forward finding (`codeteam-land finding`) for the zone that owns the file it names. A comment that names no
   file goes to the orc zone. The pull request is not held for them: the fix goes up in that zone's next squash and
   reaches the project in a later pull request.
7. **Contributing to a project the user does not own.** The team runs on the user's fork.
   - Pull requests are opened from the fork against the upstream project.
   - The manifest names the upstream project, with a key the build chooses.
   - **Agents never push to a repository the user does not own.** Every push goes to the user's own remote. The tool
     refuses a push to the upstream, and refuses a `mirror_remote` (SPEC v5.5 §25) that names it.

## Not settled
- A pull request closed without being merged. The candidate's work is still on `develop`, and nothing has said what
  happens next. This waits for Bob. Until he answers, the pipeline reports it to the orchestrator and does nothing
  else.

## Where it goes in the spec
SPEC v5.5 §12, "The publisher's step is code", once it is built (§26 step 4).
