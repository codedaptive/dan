import subprocess

from .herdr_bin import herdr_bin


def notify(title, body=""):
    subprocess.run([herdr_bin(), "notification", "show", title, "--body", body], capture_output=True, timeout=15)
