import os, pathlib

STATE = pathlib.Path(os.environ.get("CODETEAM_EFFORT_STATE", "~/.cache/codeteam/effort-mode")).expanduser()
