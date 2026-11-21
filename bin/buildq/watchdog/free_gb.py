import os
from pathlib import Path


def free_gb(path=None):
    st = os.statvfs(str(path or Path.home()))
    return st.f_bavail * st.f_frsize / 1e9
