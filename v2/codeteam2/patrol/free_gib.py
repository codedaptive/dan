"""free_gib: free space under a path, in GiB."""
import os


def free_gib(path):
    st = os.statvfs(path)
    return st.f_bavail * st.f_frsize / 2 ** 30
