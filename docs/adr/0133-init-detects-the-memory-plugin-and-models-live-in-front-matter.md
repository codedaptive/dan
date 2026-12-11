# 0133: init detects the memory plugin from Claude Code's plugin record; models live in each agent's front matter

- **Date:** 2026-12-11
- **Who decided:** The designer, on Orc-Dan #31230, from runtime's init-installs-bundle (runtime #31229). These are
  gaps §24.1 left open.
- **What changed in the spec:** SPEC v5.5 §24.1:
  - **Skills.** `memory` is placed when `~/.claude/plugins/installed_plugins.json` has an entry for MOOT's plugin,
    whatever its marketplace. With no entry or no file, it is not placed. A later `init` places it once the plugin is
    installed.
  - **Models.** "A Claude-only default roster" now says that each agent file's front matter carries its model and
    effort, and that the bundle has no roster file.
- **Why:**
  - **Skills.** §24.1 made the skill depend on the plugin but did not say how to tell. Claude Code's own record of
    installed plugins is the one place that answers it without starting a session. Reading it is not a change, so §25's
    harness-by-harness yes does not apply.
  - **Models.** Nothing reads `models.json`: every agent file already names its model and effort. A file nothing
    reads is dead.
- **A trap for the code:** the Publisher's private-terms list bars MOOT's product name standing alone, outside
  `mootx01-ce` and `mootx01.ai`, everywhere in the public tree. Code that matches the plugin's record key has to name
  it in a form that list allows.
