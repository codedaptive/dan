# 0285: A declared Rust module file runs in the repo's own test-one

- **Status:** accepted. Zonetool built it (zt-rust-module-gate, 2f1db92e6..34af1e043). Off on every team until
  creator sets the key, which creator does only when the deployed zone-tool and the repo's test-one both support it.
- **Date:** 2026-12-27
- **Who decided:** creator, under Bob's standing instruction to use focused Make testing (#61316, #61345, #61435).
  Bob did not author this decision himself. Creator's words: "Preserve refusal for repos whose own test-one cannot
  handle modules." The designer wrote the spec text and this record.

## What changed in the spec (zone/docs/SPEC.md, "A path that fixes its group")

A repo with its own test-one refused a `.rs` file under a Rust test target, whatever the group. A team now declares
that its repo's test-one runs Rust module files, with `[env] CODETEAM_TEST_ONE_RUST_MODULES = "1"`. Then, with the
group unset, a module file passes the gate as group `integration` and goes to the repo's test-one. That test-one
runs exactly the tests that module holds, and a run that selects no test is a failure. Without the key, the refusal
stands as before.

## Why

- **Focused testing.** A module file is the smallest unit a Rust change touches. Running only its tests, rather
  than the whole target, is the focused Make testing Bob asked for. Jin's `scripts/test_one.sh` already runs one
  module.
- **Opt-in, because most test-ones cannot do it.** A repo whose test-one cannot run a single module would run the
  whole target, or nothing, and report it as that file's result. The refusal stops that, so it stays the default.
- **Empty is not green.** A module selection that matches no test would otherwise read as a pass for code nothing
  ran.

## Options not taken

- **Turn it on for every repo with its own test-one.** That would widen runs, or pass empty ones, in repos that
  cannot select a module.
- **Accept non-identifier segments and `[[test]]` roots inside a target folder.** Jin's script cannot run those as
  modules, so zonetool keeps refusing them.
