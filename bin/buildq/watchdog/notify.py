import os
import subprocess


def notify(title, body):
    env = dict(os.environ, HERDR_SESSION="codeteam")
    subprocess.Popen(["/opt/homebrew/bin/herdr", "notification", "show", title, "--body", body, "--sound", "request"],
                     env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
