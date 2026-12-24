"""What several Herdr methods share: the herdr binary they run (Herdr.run, server_running, ensure_server)."""
import os
import shutil

from dan.paths.env_name import env_name

HERDR_BIN = (os.path.expanduser(os.environ.get(env_name("CODETEAM_HERDR_BIN"), "")) or shutil.which("herdr")
             or "/opt/homebrew/bin/herdr")
HERDR_RUN_TIMEOUT_S = 30
