# 0136: pull-request mode, for team projects and for contributing upstream

- **Status:** accepted, not built
- **Date:** 2026-12-11
- **Who decided:** Bob, through creator #31461: "a pr-less mode is more efficient for 1 person building a tool as a
  single effort, which is more and more the agentic way, but PRs will exist for a while for team projects". The
  OpenSSF Scorecard bar is also Bob's, through creator #31823, the same day.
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

## A pr-mode project scores high on OpenSSF Scorecard
Bob, through creator #31823: a project run in pr mode scores high on OpenSSF Scorecard (scorecard.dev) on every check
except Contributors and Fuzzing. Direct mode keeps its trade-off and is not held to this.

8. **Code-Review.** Every change reaches `main` through a pull request that the project's own reviewers approve
   (items 3 to 5). Scorecard does not count the agents' own reviews, and nothing tries to make it.
   - A hotfix (SPEC v5.5 §22) moves the team's base, `develop`, not `main`, so it too reaches `main` only through a
     pull request.
9. **Branch-Protection.** The installer and `init` offer protection for the project's `main` and ask the user before
   applying it, as SPEC v5.5 §25 asks for every change outside the team. The protection is:
   - a required review;
   - no force push;
   - required status checks.

   With a no, nothing is set.
10. **Signed commits and releases.**
    - Wuji signs commits as `git commit` would, from the user's git signing settings. This needs ccwuji 0.9.5, so a
      pr-mode team's floor is 0.9.5 (SPEC v5.5 §17 "The floor").
    - A release Dan makes carries a minisign signature.
11. **CI-Tests.** Dan waits for the project's own CI on the pull request. A failure there is filed as a fix-forward
    finding for the zone that owns the failing code, as review comments are in item 6. Dan adds no CI of its own.
12. **Token-Permissions, Pinned-Dependencies and Dangerous-Workflow.** Every workflow Dan writes under
    `.github/workflows`:
    - gives each job its own `permissions`, read-only by default;
    - pins every action by its commit hash;
    - never runs pull-request code with secrets. It never uses `pull_request_target` with a checkout of the head.
13. **Security-Policy and License.** `init` offers to add a `SECURITY.md` and a license when the project has none,
    and adds each only on the user's yes.
14. **Vulnerabilities.** No vulnerability is open in the project's lock files.
    - Each one found is filed as a security finding, so it refuses the publish as any open security finding does
      (rule 12, item 3).
    - The build chooses the scan. Scorecard itself reads OSV.
15. **The proof.** A trial repository is run in pr mode and then through Scorecard 5.7, which Bob has on his Mac. Each
    check except Contributors and Fuzzing scores high, or the build names the check and why it does not.

## Not settled
- **Scorecard checks Bob's list does not cover.** Bob's bar is every check except Contributors and Fuzzing, but his
  seven points do not say how pr mode meets six others. These wait for Bob:
  - **SAST.** It needs a static analysis tool running on every pull request, and item 11 says Dan adds no CI of its
    own. A project without one cannot score high here unless one of the two gives way. This is the one real conflict.
  - **Dependency-Update-Tool.** It needs a Dependabot or Renovate configuration. `init` could offer one, as in
    item 13.
  - **Binary-Artifacts.** It needs no binaries checked in. This is the project's matter, not Dan's.
  - **Packaging.** It needs a publishing workflow. That would be a workflow Dan writes, under item 12.
  - **CII-Best-Practices.** It needs the OpenSSF badge, which a person applies for.
  - **Maintained.** It follows from activity on the project.
- A pull request closed without being merged. The candidate's work is still on `develop`, and nothing has said what
  happens next. This waits for Bob. Until he answers, the pipeline reports it to the orchestrator and does nothing
  else.

## Where it goes in the spec
SPEC v5.5 §12, "The publisher's step is code", once it is built (§26 step 4). Items 9 and 13 also go into §25, and
item 10's floor into §17.
