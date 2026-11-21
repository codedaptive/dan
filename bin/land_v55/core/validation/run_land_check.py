# run_land_check: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def run_land_check(team: Team, a: dict, h: str, group: str) -> dict:
    """Run the installed land-check and decode its final result line."""
    suite = a["suite"].replace("{zones}", " ".join(shlex.quote(d) for ds in team.zones.values() for d in ds))
    keep = " ".join(a.get("keep", []))
    # ssh does not inherit the local team environment: pass the hang rule and selected group explicitly.
    settings = " ".join(f"{key}={shlex.quote(value)}" for key, value in hang_settings(team.cfg).items())
    # GROUP as well as CODETEAM_TEST_GROUP, as Stage 2 sets both: a repo Makefile's test-one reads GROUP (moot's
    # scripts/moot-test: TEST_GROUP=${GROUP:-unit}), so without it Stage 6 ran moot's unit tests (Bob, Q-57, D360).
    # CARGO_INCREMENTAL=0 as team_env sets it, which ssh does not carry; for the same reason a remote tier also gets
    # CODETEAM_KINDS_BY_NAME=1 when the team's switch is on (D495), and nothing added when it is off.
    kinds = "CODETEAM_KINDS_BY_NAME=1 " if not a.get("local") and kinds_by_name(getattr(team, "m", {}).get("env", {})) else ""
    cmd = (f"cd {clone_shell_path(a['path'])} && LAND_KEEP={shlex.quote(keep)} GROUP={shlex.quote(group)} "
           f"CODETEAM_TEST_GROUP={shlex.quote(group)} CARGO_INCREMENTAL=0 {kinds}"
           f"{'' if a.get('local') else settings + ' '}~/bin/land-check {h} {shlex.quote(suite)} "
           f"{shlex.quote(toolchain_cmd(a))} {toolchain_fp(a)}")
    if a.get("local"):
        cmd = cmd.replace("~/bin/land-check", "sh .git/land-check", 1)
        # No machine-wide lock: each repo's local suite starts when it has a commit to validate (Bob, 2026-11-20, D614;
        # a test proves an outcome, never how fast, rule 11, so suites of different repos need not wait on each other).
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           env=dict(team_env(team, group=None), **a.get("remote_env", {})))
    else:
        r = ssh(a, cmd)
    line = (r.stdout.strip().splitlines() or [""])[-1]
    return json.loads(line, strict=False) if line.startswith("{") else {"hash": h, "result": "error",
                                                              "detail": (r.stdout + r.stderr)[-300:]
                                                              or ("ssh timed out" if r.returncode == 124 else "")}
