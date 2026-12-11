# run: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def run(cwd, *args, check=True, env=None):
    r = subprocess.run(list(args), cwd=cwd, capture_output=True, text=True, env=env)
    if check and r.returncode:
        die(f"{' '.join(args)} failed in {cwd}:\n{r.stdout}{r.stderr}", 1)
    return r
