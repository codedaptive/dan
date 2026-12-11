import subprocess


def command_of(pid):
    r = subprocess.run(["ps", "-ww", "-o", "command=", "-p", str(int(pid))], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None
