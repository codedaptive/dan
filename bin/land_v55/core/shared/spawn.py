# spawn: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def spawn(cmd, env=None):
    """A notice: started and not waited for (problem 24, 2026-11-08: a `codeteam2 say` past its 60 s timeout at load 80
    killed the queue runner on three teams)."""
    try:
        subprocess.Popen(cmd, shell=True, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as e:
        print(f"notice not sent ({e}): {cmd[:200]}", file=sys.stderr)
