"""Read once at import: the home folder, the session's manifest and codeteam's checkout (`~` expanded)."""
import os
from pathlib import Path

HOME = Path.home()
MANIFEST = os.path.expanduser(os.environ.get("CODETEAM_MANIFEST", ""))
CT_HOME = Path(os.environ.get("CODETEAM_HOME", str(HOME / "devlop" / "codeteam"))).expanduser()
