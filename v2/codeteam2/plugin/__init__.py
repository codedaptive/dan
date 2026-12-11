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
# Tests reach subprocess and Path through the package: plugin.subprocess (test_plugin_layer.py, test_wake_run.py,
# integration/test_wake_run_launch.py) and plugin.Path (test_plugin_layer.py). Each is the shared module or class, so the patch
# reaches every file of this package.
import subprocess  # noqa: F401
from pathlib import Path  # noqa: F401

from .cbreak import cbreak  # noqa: F401
from .cmd_board import cmd_board  # noqa: F401
from .cmd_open import PLUGIN_ID, cmd_open  # noqa: F401
from .cmd_questions import cmd_questions  # noqa: F401
from .cmd_say import cmd_say  # noqa: F401
from .cmd_sleep import cmd_sleep  # noqa: F401
from .cmd_startup import cmd_startup  # noqa: F401
from .cmd_tail import cmd_tail  # noqa: F401
from .cmd_wake import cmd_wake  # noqa: F401
from .config_path import config_path  # noqa: F401
from .configured_teams import EXAMPLE_CONFIG, configured_teams  # noqa: F401
from .constants import CODETEAM2, V2_DIR  # noqa: F401
from .context import context  # noqa: F401
from .ct2 import ct2  # noqa: F401
from .find import find  # noqa: F401
from .focused_agent import focused_agent  # noqa: F401
from .focused_team import focused_team  # noqa: F401
from .focused_workspace_label import focused_workspace_label  # noqa: F401
from .herdr_bin import herdr_bin  # noqa: F401
from .herdr_json import herdr_json  # noqa: F401
from .herdr_session_name import herdr_session_name  # noqa: F401
from .manifest_info import manifest_info  # noqa: F401
from .notify import notify  # noqa: F401
from .teams_here import teams_here  # noqa: F401
from .wait_key import wait_key  # noqa: F401
from .main import COMMANDS, main  # noqa: F401
