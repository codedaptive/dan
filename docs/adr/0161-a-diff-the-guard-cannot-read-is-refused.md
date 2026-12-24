# 0161: a diff the guard cannot read is refused wherever a protected file could be written

- **Status:** accepted, not built. Hooks builds it as ff-lruykysn-2c. Its folder scope is replaced by ADR 0163:
  the refusal now applies in every folder.
- **Date:** 2026-12-17
- **Who decided:** the designer, from the documents (SPEC v5.5 §23 step 2 and the charter's "what it does" 4),
  answering Coord-hooks #35373 on the security fix-forward lruykysn#2 (sev 1).

## What changed in the spec
- **SPEC v5.5 §23 step 2, a new bullet:** diff input to `patch` or `git apply` that the guard cannot read (a
  here-doc, a here-string, process substitution or a pipe) is refused to every seat but the designer:
  - in every request folder, for its `SPEC*` and `INTERFACE*` files and the workshop paths;
  - when `workshop_files` is set, in every other worktree of the team's repository: zone folders, the integration
    folder and the live checkout;
  - in a folder the guard cannot know, such as a `cd`, `patch -d` or `git -C` to a variable.
- A folder outside the repository is not refused.

## Why
- The guard judges a readable diff's targets as writes, but it cannot tell which files an unreadable one writes.
- §23 step 2 protects a workshop path from every floor seat, the orchestrator included, whatever folder the edit is
  made in. Every worktree of the repository holds the workshop paths, so limiting the refusal to request folders
  would leave zone folders and the live checkout open.
- Refusing in every folder whenever `workshop_files` is set would also refuse folders outside the repository, where
  no protected file can be written.
- Coord-hooks offered both and picked request folders plus unknown folders for seats other than the orchestrator.
  This keeps that and adds the repository's other worktrees, without exempting the orchestrator.
