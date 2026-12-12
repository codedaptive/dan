"""What the smoke run's files share: the v2 and codeteam folders, the sandbox, and the environment it runs with."""
import os
from pathlib import Path

V2 = Path(__file__).resolve().parents[2]
CT = V2.parent
REVIEWER = "Reviewer"
LANDER = "Lander"
SANDBOX = Path.home() / "devlop" / "sandbox"
ENV = dict({k: v for k, v in os.environ.items() if k != "CODETEAM_SESSION"},
           PATH="/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin:" + os.environ.get("PATH", ""))
