# 0143: the candidate builds the release, and publish makes it the release

- **Status:** accepted, not built
- **Date:** 2026-12-11
- **Who decided:** Bob, through creator #31921: "If we want a manual gate in the future that would be on main and the
  Backporter could ask us if the release is approved. Candidate would just auto build the tools and that's the one we
  install and test; if it works, approved just makes main repeat what candidate already did."
- **Already done:** Ting's required reviewer in its GitHub environment was removed the same day, on creator's side.

## What changed in the spec
- **SPEC v5.5 §12 step 8, new: "The release",** for a repository that ships builds.
  1. **No manual gate in any GitHub environment, ever.**
  2. **Each push of `candidate` builds the full signed release.** That means every platform, checksums, minisign
     signatures and provenance. The build becomes a GitHub pre-release tagged with the candidate commit's version. We
     install and test that build.
  3. **`[land] release_gate`**, set by creator:
     - `"none"`, the default: the publisher publishes once the candidate built and tested clean.
     - `"ask"`: the Backporter first asks Bob in chat `release <tool> <version> approved?`, and publishes only on his
       yes.
  4. **`codeteam publish` refuses while the candidate's release build has not passed.** Otherwise it moves `main` to
     the candidate commit and clears the pre-release mark. The same binaries and checksums become the release, with
     no second build.
  5. **In pull-request mode** (ADR 0136), the merge does the same.
- **SPEC v5.5 §25 step 2, "The flow":** promote's push builds the pre-release, and publish makes it the release.
- **Added the same day: the version** (Bob, global rule 17, through creator #32242: "Put the scheme in the
  release-flow spec (ADR 0143) so promote and publish name versions this way"). §12 step 8 gains "The version":
  - A tool still building its spec releases `0.x.y`, and its release is `1.0.0` once its spec is built and it works
    on found work.
  - After that, a new feature moves the second number and sets the third to 0, and a bug-fix-only release moves the
    third. The first number stays 1.
  - Dan keeps `0.x` until the Dan charter gap list (creator #30157) is built. That release is `1.0.0`.
  - The publisher picks the number from what `main..candidate` carries. `codeteam promote` refuses a version that is
    not one of the next numbers after the last release, and `codeteam publish` names the version it releases.
  - The designer's calls, on Backporter #32247 ("Please have the spec name the current 0.x.y and which number a CE
    cut moves"), where rule 17 is silent:
    - at `0.x` the numbers move as after `1.0.0`: a feature moves the second, only fixes the third;
    - a tool with no release under the scheme starts at `0.1.0`, tagged `v0.1.0`, in place of its date tags;
    - so Dan's first CE release under rule 17 is `v0.1.0`.

## Why
In Bob's words, approval "just makes main repeat what candidate already did". The thing that is tested is the thing
that ships. A second build at publish would ship binaries that no one installed or tested. The one gate a team may
add is a question to Bob, not a GitHub environment that waits on a person.

## Not settled
(2026-12-12, ADR 0146: the interim for "tested clean" is now in the spec, §12 step 8; the version promoted twice is
§14 item 4.)
- **What records "tested clean".** It is not yet settled what records that our install-and-test of the pre-release
  passed. G9 has already passed on the commit, because promote requires it (§12 step 1), and publish checks that the
  release build passed. Until Bob says more, those two are the record. The install test of the pre-release is the
  publisher's own check before it runs `publish`.
- **A version promoted twice.** A candidate promoted again without a version bump would reuse a tag that already has
  a pre-release. The build says what it does in a `Chose:` line: it replaces the unpublished pre-release, or refuses
  the promote.
