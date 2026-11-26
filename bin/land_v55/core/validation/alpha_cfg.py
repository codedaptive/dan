# alpha_cfg: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def alpha_cfg(team):
    """The validation tier: [land.alphallm] remotely or [land.validate] locally, defaulting to a local `validate-suite`
    (cmd_validate_suite: the repo's integration and validation folders, each run in place by zone-tool test), or None
    when it lacks a host, path or suite. An unknown `shell` value refuses here, where the tier is read (tier_host)."""
    a = team.cfg.get("alphallm") or team.cfg.get("validate") or {}
    if not a and "land" in team.m:
        # Keep validation separate from the work order and recheck trees so later landings cannot change its inputs.
        a = {"local": True, "path": str(team.dir / "validate"), "toolchain": ["true"], "steps": True,
             "suite": f"{shlex.quote(sys.executable)} {shlex.quote(str(Path(__file__).resolve()))} "
                      f"{shlex.quote(str(team.manifest))} validate-suite"}
    if a.get("local") and not a.get("host"):
        a = {**a, "host": "local"}
    if a.get("local") and a.get("path"):
        a = {**a, "path": os.path.expanduser(a["path"])}
    tier_host(a)
    if not a.get("host") or not a.get("path") or not a.get("suite"):
        return None
    return a
