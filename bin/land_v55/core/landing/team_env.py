# team_env: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def team_env(team, group="unit"):
    """The team environment, explicit test group and build-queue hang settings, with CARGO_INCREMENTAL=0 whatever the
    team's [env] says. None leaves the suite to choose its group."""
    # Set and empty defeats make's ?= timeout/cache defaults; a team's explicit [env] flags still take precedence.
    env = dict(os.environ, ZONE_TEST_ONE_FLAGS="", ZONE_TEST_FLAGS="")
    # {root} and {home} as v1 expands them for sessions (aimodel's MOOT_CHECKOUT = "{root}/moot/current" reached its
    # gate unexpanded, and 344 tests errored on the literal path)
    explicit = team.m.get("env", {})
    env.update({k: os.path.expanduser(str(v).replace("{root}", str(team.root)).replace("{home}", str(team.root / "team")))
                for k, v in explicit.items()})
    # [land]'s hang_min and hang_cpu_pct replace an inherited value but not one the team's [env] names itself.
    env.update({k: v for k, v in hang_settings(team.cfg).items() if k not in explicit})
    if "PYTHONDONTWRITEBYTECODE" not in explicit:
        # The landing tool's trees outlive a run: a bytecode cache one run writes, a later test that reads the tree
        # finds (Orc-Aimodel #4014, D367).
        env["PYTHONDONTWRITEBYTECODE"] = "1"
    # Over a team's [env]: a landing builds once in a fresh or warm tree, so incremental data is overhead (half or
    # more of a cargo-target: tessera, 4.4 of 8.2 GB and 6.3 of 8.6 GB) and sccache cannot cache incremental compiles.
    # Sessions get their env from their launch scripts, not here: this changes only the landing tool's builds
    # (SPEC-cargo-incremental section 1.3).
    env["CARGO_INCREMENTAL"] = "0"
    if group:
        env["GROUP"] = env["CODETEAM_TEST_GROUP"] = group
    else:
        env.pop("GROUP", None)
        env.pop("CODETEAM_TEST_GROUP", None)
    env.update({"MAKEFILES": str(HERE.parent / "zone" / "zone.mk"), "CODETEAM_HOME": str(HERE.parent),
                "ZONE_JOB_WAIT": "0",           # the gate waits for its queued tests however long (0: no limit)
                "ZONE_CHECK": "0", "CODETEAM_LANDING": "1", "CODETEAM_MANIFEST": str(team.manifest)})
    if "TMPDIR" not in team.m.get("env", {}):     # like an agent's scratchpad: tests may refuse /var/folders
        tmp = team.dir / "tmp"
        if not tmp.is_dir():
            tmp.mkdir(parents=True, exist_ok=True)
            subprocess.run(["tmutil", "addexclusion", str(tmp)], capture_output=True)
        env["TMPDIR"] = f"{tmp}/"
    return env
