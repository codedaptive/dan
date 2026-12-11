# 0140: the installer offers Grok Build, desktop and CLI, and not Cursor

- **Status:** accepted, not built
- **Date:** 2026-12-11
- **Who decided:** Bob, through creator #31652: drop Cursor from the harnesses the installer offers, and add Grok
  Build, desktop and CLI.
- **Order:** creator queued this for when the stop lifts. It follows the orders already queued.

## What is to be built
1. **Cursor leaves the installer's list.** `codeteam install` (SPEC v5.5 §25 step 4) never lists Cursor and never
   writes under `~/.cursor`. §25 step 4's example of a harness Dan learns later becomes "Codex or another".
2. **Grok Build joins the list.** It is one harness with two front ends, and they share one settings folder, `~/.grok`:
   - **The CLI** is `~/.local/bin/grok`, a link to `~/.grok/bin/grok` (grok 2.0.15 on creator's Mac).
   - **The desktop app** is `/Applications/Grok Build.app`. It runs the same agent host from `~/.grok`, so it reads
     the same settings.

   The installer asks once for Grok Build. One yes covers both front ends, and one no leaves both alone.
3. **What Dan would write there, and how.** The installer shows these before it asks:
   - **Trust.** Each team folder goes into `~/.grok/trusted_folders.toml`. This is what Dan writes into
     `~/.claude.json` for Claude Code.
   - **MCP servers.** Dan adds a server the team's agents need with `grok mcp add` and removes one with
     `grok mcp remove`. It edits `~/.grok/config.toml` by hand only for a change `grok mcp` cannot make. Servers already
     there, such as `[mcp_servers.mootx01]`, are left as they are.
   - With a no, none of this is written. Each agent then stops at Grok Build's own trust prompt, as §25 step 4 says for
     Claude Code.
4. **The record.** `~/.codeteam/install.toml`'s `[harness]` table (ADR 0138) gains the key `grok_build`, beside
   `claude_code`.
5. **Finding it.** The installer offers Grok Build when `~/.grok/bin/grok` or `/Applications/Grok Build.app` exists.
   The app's bundle still names Cursor (`com.todesktop.230313mzl4w4u92`, 3.34.8). A check that reads bundle names
   takes it as Grok Build, never as Cursor.

## Checked before it is relied on
- **The desktop app reads `~/.grok`.** The build confirms this on the Mac before it relies on it. If the app reads
  elsewhere, the desktop gets its own key and its own question. The commit's `Chose:` line says so. It never writes
  `~/.cursor`.

## Not settled
- **Skills and slash commands.** `~/.grok/skills/<name>/` and `~/.grok/commands/*.md` exist. Nothing says that Dan
  writes there. Until Bob says, it writes neither.

## Where it goes in the spec
SPEC v5.5 §25 steps 1 and 4, once it is built (§26 step 4).
