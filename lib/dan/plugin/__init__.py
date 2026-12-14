"""codeteam2 as a herdr plugin: a thin layer over the core.

herdr runs these through plugin/run.sh (see plugin/herdr-plugin.toml). Each one is an ordinary
codeteam2 command underneath; the plugin only works out which team it is about and where to show
it. The core (`codeteam2 <verb> <manifest>`) runs without the plugin, and the plugin adds:
- startup: when herdr's server starts, try `up --resume --if-was-up` for each team here whose
  entry in the plugin's teams.toml says autostart = true; print each outcome and try to append it
  to the startup log;
- a board, a message tail, a "say" prompt and the questions file, in herdr popups;
- wake and sleep for the session in the focused pane; wake starts `plugin wake-run` detached, an
  internal command herdr-plugin.toml does not list, which runs launch and shows its outcome.

herdr plugins are global to the user and run for every herdr session, so team actions select only
teams using the current herdr session; startup also logs when there are no autostart teams here.

The plugin's config is HERDR_PLUGIN_CONFIG_DIR/teams.toml:

    [[team]]
    manifest = "~/devlop/team-codeteam-jj/design/codeteam-jj/teams/forge.toml"
    autostart = true
"""

KIND = "logic"
