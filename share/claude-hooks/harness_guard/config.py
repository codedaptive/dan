"""Read once at import: the home folder, the session's manifest and codeteam's checkout."""
import os
from pathlib import Path

HOME = Path.home()
MANIFEST = os.environ.get("CODETEAM_MANIFEST", "")
CT_HOME = Path(os.environ.get("CODETEAM_HOME", str(HOME / "devlop" / "codeteam")))
