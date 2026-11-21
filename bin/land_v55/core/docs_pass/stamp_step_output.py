# stamp_step_output: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def stamp_step_output(done) -> str:
    text = ((done.stdout or "") + (done.stderr or "")).strip()
    return text[-1500:] if len(text) > 1500 else text
