# 2032: the roles that never edit run git read-only

- **Status:** accepted. Hooks builds it in the zone guard.
- **Date:** 2026-12-24
- **Who decided:** Bob, via creator #5799, on the designer's question read-only-git-guard: "Approve mechanical
  read-only Git by default for all six non-editing roles in all folders. Permit reads, refuse mutations including
  checkout and switch. Use role names and configurable overrides per policy."

## What changed in the spec

- **SPEC v5.5 §8, "What an agent runs".** A new rule, "The roles that never edit run git read-only":
  - The six roles are `change-reviewer`, `spec-guard-check`, `preflight-checker`, `root-cause-investigator`,
    `test-scout` and `security-reviewer`. The rule holds in every folder, as a session or a subagent.
  - These roles may run only the git reads on a named list. Every other verb is refused before it runs, `checkout`
    and `switch` included. The refusal names the role, the verb and the setting.
  - The manifest's `[zone_guard] read_only_git` sets which agent keys the rule covers. When it is absent, the list is
    the six roles. The guard's tests prove both modes.

## Why

- **A reviewer moved a folder.** Kong's check agent ran `git checkout --detach` in a request folder. Only prompt text
  told these roles not to, and that is not a check.
- **A list of allowed reads fails closed.** A list of refused verbs misses any verb it does not name. With an
  allowed list, a verb nobody thought of is refused, and the refusal says how to lift it.
- **Role names, and a setting per team.** Roles are named by agent key, as memory access names them (herdr-core
  §10.8.2), so a display name never changes the rule. A team that needs another mode sets the manifest key, and the
  default stays the same everywhere else.

## Options not taken

- **A list of refused verbs** (checkout, switch, reset, restore, stash, commit, merge, rebase, clean, worktree).
- **No check, prompt text only.**
