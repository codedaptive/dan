host: object  # set by bin/codeteam-rt before this file runs: its globals, read at call time


def make_target(swt, target):
    if swt and host.Path(swt).is_dir():
        r = host.subprocess.run(["make", "-C", swt, target], capture_output=True, text=True)
        host.log(f"make {target} in {swt}: exit {r.returncode}")
