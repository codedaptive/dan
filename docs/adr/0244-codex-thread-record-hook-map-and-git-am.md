# 0244: The Codex thread record and hook map as built, and git am judged as a patch reader

- **Status:** accepted. The `git am` line goes into `lib/dan/hooks/zone_guard/SPEC.md`'s patch-reader paragraph in
  hooks' docs pass.
- **Date:** 2026-12-24
- **Who decided:** the designer, taking hooks' picks (#50206 on tptsnkur#106 and #107; #50210 on tptsnkur#124).

## What changed in the spec

SPEC v5.5 §33:
- **Step 7, the thread record.** `codex-thread.py` writes `{harness, thread_id, source}` beside the seat's context
  record, at the context record's path with the suffix `.thread.json`. Loop reads it through the same path function
  and takes the thread only for `harness` `codex` with a non-blank `thread_id`. This replaces "Loop keeps the thread
  id in the seat's session record, beside a `harness` field", which named neither the file nor its keys.
- **Step 3, the map.** `share/claude-hooks/codex-map.json` (`codex`, `entry`, `entries` of
  `{hook, args, event, matcher, timeout}`, and `not_mapped` of `{hook, why}`) is the one statement of which Dan hook
  runs on which Codex event.
- **Step 3, the call.** Each entry runs `codex-hook.py <hook> <args>...`. It does nothing outside a Dan session,
  writes one log line for a bad name, and otherwise passes the hook's exit and its output, turned into Codex's answer
  for the event.

The zone guard: `git am` is a patch reader like `git apply` and `patch`. The paths in the patch it reads are judged
against the walls, at the top level and inside a command substitution alike. `git hash-object --stdin` and
`git update-index --stdin` stay unjudged.

## Why

- **One writer and one reader need one written contract.** The hook and loop each built the path and keys, and they
  agree today only because both call `context_state_path`. The spec now names what both must keep.
- **The map is what a reviewer checks the plugin against.** It already exists and a test pins it. The spec names
  it so codex-map.json's own reference to §33 points at text that exists.
- **`git am` writes tracked files and commits.** It is an ordinary command an agent uses to apply a patch, so it
  falls in the guard's scope under Bob's guardrails ruling (creator #50151).
- **`hash-object` and `update-index --stdin` write no tracked file.** They write only git's own store and index. An
  agent reaching outside its walls with them is building a way around the guard, which is a documented limit under
  the same ruling. Kong's review of the squash's diff still sees every path it changes.
