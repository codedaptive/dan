import os
import subprocess

from dan.paths.env_name import env_name
from dan.paths.new_stored_names import NEW_STORED
from dan.team.constants import CODETEAM2, TEAMS


def say(to: str, text: str) -> None:
    subprocess.run([str(CODETEAM2), "say", str(TEAMS / "codeteam-jj.toml"), "general", NEW_STORED.sender, "NOTE", to, text],
                   capture_output=True, text=True, timeout=60, env={**os.environ, env_name("CODETEAM_MAIL_FORWARDED"): "1"})
