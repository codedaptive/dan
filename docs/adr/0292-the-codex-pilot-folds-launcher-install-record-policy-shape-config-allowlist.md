# 0292: the Codex pilot folds: the launcher, the install record, the policy's shape, the config allowlist

- **Status:** partly built. Loop's launcher is published (68e81fbb6, develop-1.2.x). Shared's policy reader and allowlist are being built (#64959, #65006, #65114).
- **Date:** 2026-12-28
- **Who decided:**
  - Orc-Dan, as floor choices: the policy's shape (#64963) and the provider auth keys (#65116);
  - loop's launcher wording (handback-1, fix-forward lwmnuwxz#4, Orc-Dan #65159);
  - the designer: codex-config-allowlist (Orc-Dan #65009, shared #64964 and #65006).
- **Why:** Bob's Dan 1.2.x work order (creator #64927) makes Codex a primary harness. These are the gaps the Codex-only pilot met.

## What changed in the spec (SPEC v5.5 §33)

- **Step 1, prepared before the pane.**
  - Loop prepares the seat profile before it creates the pane.
  - A refused profile, or an unreadable install record, writes a seat fault and leaves the seat stopped.
  - The launch script runs the Codex argv directly.
  - A recorded thread is resumed; with none, the launch is fresh. A Claude transcript id never chooses a Codex thread.
- **Step 1, the policy's shape.**
  - The host policy has the shape of the team's `config.toml`, so the launch check compares the two key by key.
  - In the provider table, `env_key` is optional, for a provider that authenticates by headers alone.
  - `requires_openai_auth` is allowed only as `false`. Any other key is refused.
  - Creator's host policy has no `env_key` and sets `requires_openai_auth = false`, and the first reader refused it.
- **Step 1, the config allowlist.** The team's `config.toml` may also hold:
  - `[marketplaces.dan-<team>]`, for this team's own local marketplace only;
  - `[features.multi_agent_v2] enabled`;
  - `[agents] max_depth`.

  §33 steps 4 and 8 already needed these. None of them is a routing key, so Designer-Aimodel's conditions (creator #45576, #45604) hold. Another marketplace, another key in these tables, and any nested routing key stay refused.
- **Step 7, no mail in the first prompt.** Mail stays queued until the seat's thread record is written.
- **Step 11, the install record.**
  - The manifest's `[v2] install_record` may name the team's own install record, with `~` expanded. The host's record is the default.
  - Launch credentials are inherited through the process environment and never copied into the launch script.

## Left open

- **Seat effort.** codex-map.json says a Codex seat's effort comes from its profile, but step 1's profile allowlist admits no effort key. Adding `model_reasoning_effort` waits on Designer-Aimodel's agreement.
- **The scheduler's CONDITIONS.md line.** It is loop's to write, in its zone's docs pass.

## Amendment 1 (2026-12-29): the first mail is typed

- **Who decided:** the designer, decision codex-first-turn (Orc-Dan #65447; loop's proposal).
- **Why:** the pilot seat (pid 94522) started natively and waited forever. Step 7 held all mail until the thread record existed, but Codex makes no thread before its first turn.
- **What changed (§33 step 7):** loop types a fresh seat's oldest queued mail into its pane, through the existing typing path, and marks it delivered once. Later mail is queued to the thread.
- **Options not taken:**
  - a fixed start prompt: text nobody sent, and a turn spent on it;
  - the first mail as Codex's prompt argument: message text inside the checked launch argv, and lost on a resume.
