"""Start the entry with a Python supporting tomllib before opening any team resources."""
import os
import shutil
import subprocess
import sys
from pathlib import Path


def require_python(entry, missing):
    if sys.version_info >= (3, 11):
        return
    for candidate in ("/opt/homebrew/bin/python3", "python3.14", "python3.13", "python3.12", "python3.11",
                      "/usr/local/bin/python3"):
        exe = shutil.which(candidate) or (candidate if Path(candidate).is_file() else None)
        if exe and os.path.realpath(exe) != os.path.realpath(sys.executable):
            probe = subprocess.run([exe, "-V"], capture_output=True, text=True)
            if probe.returncode == 0 and probe.stdout.startswith("Python 3."):
                minor = probe.stdout.split(".")[1]
                if minor.isdigit() and int(minor) >= 11:
                    os.execv(exe, [exe, entry, *sys.argv[1:]])
    sys.exit(missing)
