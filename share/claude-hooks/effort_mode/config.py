import os, pathlib

STATE = pathlib.Path(os.environ.get("CODETEAM_EFFORT_STATE", pathlib.Path.home() / ".cache" / "codeteam" / "effort-mode"))
