# 0146: the release reads its version from the package file, and "tested clean" is spelled out

- **Status:** accepted, not built (land's promote-publish part B builds it)
- **Date:** 2026-12-12
- **Who decided:**
  - Creator #32425, answering land #32414 from Bob's release flow: the release workflow is the Backporter's; Dan
    needs no new credential; the version comes from the repository's package file; the last release is the highest
    `v<version>` tag on `main`.
  - The designer, on Orc-Dan #32454 (land #32419), folded those answers in. It also moved into the spec what ADR
    0143 had already settled, and fixed one word. Nothing here is a new question for Bob.

## What changed in the spec
- **SPEC v5.5 §12 step 1 (promote).** Promoting the commit `candidate` already holds moves and pushes nothing, so no
  release workflow runs again. This follows from the fast-forward-only move.
- **SPEC v5.5 §12 step 8, "Whose the workflow is", new:**
  - the release workflow lives in each repository that ships builds, and it is the Backporter's;
  - the pattern is mootx01-ce's `candidate.yml` and `release.yml`;
  - Dan only pushes branches, with the existing remote auth;
  - the signing keys are repository secrets that the Backporters set.
- **SPEC v5.5 §12 step 8, "The version":**
  - the version is read from the package file at `<commit>`: `Cargo.toml`, `package.json`, `pyproject.toml` or the
    Swift version file;
  - the last release is the highest `v<version>` tag reachable from `main`;
  - the publisher picks the number from `main..<commit>`;
  - promote's refusal names `<commit>`, the `develop` commit of step 1, where the text had said "a candidate commit".
- **SPEC v5.5 §12 step 8, "Tested clean", new:**
  - G9 passed on the commit, which promote requires;
  - the release build passed, which publish checks;
  - the publisher's own install test of the pre-release passed;
  - no other record is kept or checked. This is ADR 0143's "Not settled" interim, which is now in the spec.
- **SPEC v5.5 §14 item 4, new:**
  - a later `develop` commit promoted with the same unreleased version is open for Bob;
  - until he says, the build decides in a `Chose:` line whether `promote` replaces the unpublished pre-release or
    refuses.
  - Items 4 and 5 are now 5 and 6.

## Why
- **Builders need the answers in the spec.** Land is building promote-publish part B now, and seats build from the
  spec, not from messages or ADRs.
- **Most of this was already decided.**
  - "Tested clean" was settled as an interim in ADR 0143.
  - The same-commit case follows from §12 step 1's fast-forward rule.
  - Creator's answers fill in setup and ownership that §12 left unnamed. They follow Bob's release flow ("the one we
    install and test"), and they change no gate.
- **The version promoted twice stays open.** Both choices are reasonable, and neither follows from the documents:
  - replacing the pre-release keeps the release numbers without gaps;
  - refusing it keeps every tag once-built.
