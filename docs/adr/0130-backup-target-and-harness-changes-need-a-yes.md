# 0130: The backup's target is a setting, and no harness file changes without a yes

- **Date:** 2026-12-11
- **Who decided:** Bob, 2026-12-11, through creator #31188, marked required, replacing "state the defaults":
  "(1) Backup's push target is a setting: 'candidate' (the default: a candidate remote/branch set, never origin),
  'origin', or 'custom'. With custom, the installer asks the user for the default target, and ccdan init (codeteam
  init today) shows that default and lets the user keep it or override it for that team. (2) The installer asks,
  harness by harness (Claude Code, Codex, Cursor and the rest it would change), whether to modify it; the user
  approves or declines each, the way MOOT's installer does. Nothing in ~/.claude.json or any harness file changes
  without that yes. The README's needs-and-touches block then says what each answer does."
- **What changed in the spec:** SPEC v5.5 has a new §25, "What Dan changes outside the team, and who says yes".
  - An installer, `codeteam install`, run once per machine. It records its answers. With no record, no harness file
    changes and the default target is `candidate`. Creator runs it on our machines before the code publishes.
  - `backup_target` takes `candidate` (the default), `origin` or `custom`. `custom` uses `backup_remote`. `init`
    offers the installer's default for each team.
  - Each harness Dan would change gets a yes or no. A no leaves its files alone, and the agent meets the harness's
    own trust prompt.
  - The README's defaults table gives way to the installer's questions.
- **Why:** the round-3 README review (creator #30776) found Dan acting outside the team folder by default. It pushed
  to `origin` and edited `~/.claude.json`. The first README pass stated those defaults and how to turn them off. Bob
  chose to change the defaults instead.
- **The designer's calls, where Bob's words leave the form open** (sent to creator to confirm with Bob):
  - **"A candidate remote/branch set":** read as the repository's remote named `candidate`, pushed under
    `refs/backup/<branch>` as today. With no such remote, the backup does not push, as with no `origin` before.
  - **The installer's name:** `codeteam install`, beside `init`; `ccdan install` once the program is renamed.
  - **Where the per-team choice lives:** in the manifest, as `backup_target` and `backup_remote`, so the choice is
    visible and runs the same on every start. A manifest that sets them is not asked. Our running teams set
    `backup_target = "origin"` before the default changes, so none of them stops backing up.
  - **Where the harness answers apply:** both writers of `~/.claude.json` obey them, `init`'s trust step and
    `codeteam2 up`'s folder approval. Runtime's skip setting (#30805) is covered by the no.
