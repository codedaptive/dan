# 0212: a sparse request folder's check runs in a full detached checkout of its exact HEAD

- **Date:** 2026-12-23
- **Status:** accepted. Land builds it as tool-check-full-tree (saved f7b9351bc and 91f5f1a15, not joined).
- **Who decided:**
  - Bob approved it, via creator #47018 ("For checks requiring a complete workspace, run in a temporary full
    detached checkout of the exact sparse request HEAD. Preserve original request identity and checked commit in
    the record, exclude unrelated state, verify cleanup on success and failure");
  - creator asked for this ADR (#47017);
  - land raised it (Coord-land, 20:37) after Kong's severity 1 check.

## What changed in the spec

`zone/docs/SPEC.md`, land's `tool-check`, gains "A sparse request folder is checked in a full tree":
- the check runs in a temporary full detached checkout of the request's exact HEAD;
- the checkout holds the committed tree only;
- the record keeps the request's key, the folder, the `checked_head` and the root files read;
- a kept pass is identified by the commit's tree;
- cleanup happens on every exit, and a failed removal is one `full-tree-cleanup` fault line.

## Why

- **A sparse folder cannot answer some checks.** ccvcslib's request held the root `Cargo.toml` workspace and README
  but no member crate. So `cctao` could not resolve the workspace, and a correct request was refused. Widening the
  folder would change the request's walls.
- **The exact HEAD and nothing else.** The check judges what the request committed. An uncommitted or untracked
  file in a seat's folder, or another folder's state, must not reach it. That is why the checkout is made from the
  commit, not copied from the folder.
- **One identity.** The record names the request and the commit. So the folder that ran it does not matter, and a
  kept pass (ADR 0210) answers the same check from either place. Nothing is checked twice.
- **No leftovers.** Each check would otherwise leave a full worktree behind. Removal on every exit, with a fault
  line when it fails, keeps the disk clean without letting a cleanup problem change a verdict.

## Options not taken

- **Take the sparse branch out.** The check would run at the sparse folder's top as before, and ccvcslib's correct
  request would stay refused.
- **Copy the folder's files into a full tree.** Uncommitted and unrelated state would reach the check.

## Amendment 1 (2026-12-23): as built, and an unreadable HEAD (Coord-land #47519, Kong)

zone/docs/SPEC.md records land's build (tool-check-full-tree, 1e92831c0):
- a detached worktree of the zone clone at the HEAD read before the check, in a `dan-tool-check-` folder;
- the record's `commit`, `checked_head` and `tree`, plus a `root_files` key in manifest order;
- unsaved work refused, exit 2, before any checkout;
- cleanup by force removal, discard and prune;
- only the `--wo` sparse folder takes the full tree.

**An unreadable HEAD is a could-not-run.** Land's build ran the check in the partial tree when the sparse folder's
HEAD could not be read. That is exactly the check Bob's ruling replaced: a partial tree can pass a request that a
full tree fails, as the Mini's root `Cargo.toml` showed. So it now could not run (exit 2) and records nothing. This
follows from Bob's ruling, which this ADR records, so it was not put to him again. §28 makes it a tool fault, not a
stop, and the `could not run` line names the cause.
