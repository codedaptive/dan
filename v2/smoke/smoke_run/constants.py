"""What the smoke run's files share: the v2 and codeteam folders, the sandbox, and the environment it runs with."""
import os
from pathlib import Path

from dan.paths.env_name import env_name
from dan.paths.state_root import state_root

_SESSION = env_name("CODETEAM_SESSION")
V2 = Path(__file__).resolve().parents[2]
CT = V2.parent
REVIEWER = "Reviewer"
LANDER = "Lander"
SANDBOX = state_root(Path.home()) / "sandbox"
ENV = dict({k: v for k, v in os.environ.items() if k != _SESSION},
           PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + os.environ.get("PATH", ""))
