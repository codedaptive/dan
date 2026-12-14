from __future__ import annotations

host: object


def land_on_lock_regen(team: Team, folder: Path, onto: str, squash: str,
                       landing: codeteam_jj.Landing) -> codeteam_jj.Landing:
    paths = landing.conflicts
    if landing.landed or not paths or any(host.Path(path).name != "Cargo.lock" for path in paths):
        return landing
    try:
        resolution = host.cargo_lock_resolution(team, onto, squash, paths)
    except SystemExit:
        return landing
    if resolution is None:
        return landing
    try:
        answer = host.codeteam_jj.codeteam_ccwuji(["land", squash, "--resolution", resolution], folder)
    except host.codeteam_jj.JjError as error:
        after = host.git(team.repo, "rev-parse", "-q", "--verify", f"refs/heads/{team.integration}", check=False)
        if after.returncode or after.stdout.strip() != onto:
            raise
        print(f"ccwuji refused lock resolution {resolution}: {' '.join(str(error).splitlines())}")
        return landing
    print(f"lock-regenerated: {', '.join(paths)} on the resolution {resolution}")
    return host.codeteam_jj.Landing(True, answer["integration"], (), (), tuple(answer.get("settled", ())))
