host: object  # set by bin/codeteam-check-team before this file runs: its globals, read at call time

__all__ = ('CATALOG', 'check')

CATALOG = host.HOME / "dev_docs" / "simple-machines-docs" / "shared" / "agent_catalog" / "v4"


def check(team):
    mpath = host.CT / "teams" / f"{team}.toml"
    print(f"== {team}")
    if not mpath.exists():
        host.say(False, f"manifest {mpath}")
        return
    m = host.tomllib.loads(mpath.read_text())
    env = m.get("env", {})
    repo = host.Path(m["repo"]).expanduser()
    root = host.Path(host.os.path.expanduser(m.get("worktree_root") or f"~/devlop/team-{team}"))
    home = root / "team"
    rust, swift = host.has_file(repo, "Cargo.toml"), host.has_file(repo, "Package.swift")
    host.say(None, f"repo {repo} ({'rust ' if rust else ''}{'swift' if swift else ''}".strip() + ")")
    # R-41's package rows, loaded by path here rather than at import: loading this script must run nothing.
    spec = host.importlib.util.spec_from_file_location(
        "package_checks", host.Path(__file__).resolve().parents[1] / "package_checks.py")
    module = host.importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for row in module.package_checks(repo, m.get("lanes", [])):
        host.say(*row)

    # remotes
    for line in host.git(repo, "remote", "-v").splitlines():
        url = line.split()[1]
        if "github" in url:
            host.say(url.startswith("https://"), f"remote {line.split()[0]} {url}", "use https://github.com/... (gh)")
            break

    # build settings
    if rust:
        for k, v in (("CODETEAM_CARGO_TARGET", "1"), ("CODETEAM_WARM", "1"), ("CARGO_INCREMENTAL", "1"),
                     ("CARGO_PROFILE_DEV_DEBUG", "line-tables-only"), ("CARGO_PROFILE_TEST_DEBUG", "line-tables-only"),
                     ("CARGO_PROFILE_RELEASE_LTO", "false"), ("CARGO_PROFILE_RELEASE_CODEGEN_UNITS", "16")):
            host.say(env.get(k) == v, f"[env] {k} = {v}", f"set it in teams/{team}.toml")
        host.say(str(env.get("RUSTC_WRAPPER", "")).endswith("sccache-wt/sccache"), "[env] RUSTC_WRAPPER = sccache-wt",
            "codeteam/bin/sccache-wt/sccache")
    if swift:
        xc = env.get("MOOT_SWIFT_XCODE") == "1" or "swift-test-xcode" in str(env.get("ZONE_TEST_ONE_CMD", ""))
        host.say(xc, "Swift builds through Xcode's compile cache (MOOT_SWIFT_XCODE=1 / swift-test-xcode)",
            "plain `swift test` rebuilds every package in every worktree")
        host.say(env.get("MOOT_SWIFT_XCODE") == "1" or env.get("CODETEAM_WARM") == "1",
            "new worktrees are warmed (MOOT_SWIFT_XCODE=1 or CODETEAM_WARM=1)")
    host.say(bool(env.get("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE")), "[env] CLAUDE_AUTOCOMPACT_PCT_OVERRIDE")

    # build output ignored
    common = host.Path(host.git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir") or repo / ".git")
    ignored = (repo / ".gitignore").read_text() if (repo / ".gitignore").exists() else ""
    ignored += (common / "info" / "exclude").read_text() if (common / "info" / "exclude").exists() else ""
    for d in (["cargo-target"] if rust else []) + ([".build"] if swift else []):
        host.say(d in ignored, f"{d}/ ignored by git", "add it to the repo's info/exclude")
    spec = host.importlib.util.spec_from_file_location(
        "record_ignore_checks", host.Path(__file__).resolve().parents[1] / "record_ignore_checks.py")
    module = host.importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    for row in module.record_ignore_checks(
            lambda name: host.subprocess.run(["git", "-C", str(repo), "check-ignore", "-q", name]).returncode == 0):
        host.say(*row)

    # make targets (codeteam's zone.mk is loaded through MAKEFILES)
    mk = dict(host.os.environ, MAKEFILES=str(host.CT / "zone" / "zone.mk"), CODETEAM_HOME=str(host.CT))
    for tgt, extra in (("zone-test-one", ["DIR=."]), ("zone-test-status", []), ("zone-clean", []), ("warm", [])):
        r = host.subprocess.run(["make", "-n", "-C", str(repo), tgt, *extra], env=mk, capture_output=True, text=True)
        host.say(r.returncode == 0 or "No rule" not in r.stderr, f"make {tgt}", (r.stderr.strip().splitlines() or [""])[-1][:100])
    r = host.subprocess.run(["make", "-n", "-C", str(repo), "check"], env=mk, capture_output=True, text=True)
    host.say(True if "No rule" not in r.stderr else None, "make check (the quick type-check)",
        "none: the push gate is the manifest's `gate`")

    # agents from the catalog
    prod = host.CATALOG / "products" / team
    host.say((prod / "product.toml").exists(), f"catalog product products/{team}")
    pmd = prod / "rules" / "product.md"
    text = pmd.read_text() if pmd.exists() else ""
    host.say("Test calls" in text, "product.md has a Test calls table")
    host.say("whole zone" in text.lower(), "product.md has a whole-zone row", "one call per port for a whole zone")
    agents = home / "claude" / "agents"
    first = next(iter(sorted(agents.glob("*.md"))), None) if agents.exists() else None
    link = host.os.readlink(first) if first and first.is_symlink() else ""
    host.say(f"v4/build/{team}" in link, "team/claude/agents link to the v4 build", f"generate.py {team} --install")
    skills = home / "claude" / "skills"
    for sk in ("refocus", "zone-tests", "codegraph"):
        host.say((skills / sk / "SKILL.md").exists(), f"skill {sk} installed")
    host.say((home / "claude" / "hooks" / "capture-metrics.sh").exists(), "hooks/capture-metrics.sh (status line)")
    host.say((home / "claude" / "commands" / "prepare-for-compact.md").exists(), "commands/prepare-for-compact.md")
    if (home / "claude" / "skills" / "codegraph" / "SKILL.md").exists():
        same = (home / "claude" / "skills" / "codegraph" / "SKILL.md").read_bytes() == \
               (host.CATALOG / "skills" / "codegraph" / "SKILL.md").read_bytes()
        host.say(same, "codegraph skill matches the catalog", f"generate.py {team} --install")

    # CodeGraph index in every standing worktree (2026-11-06: 28 of moot's 41 had none)
    import re as _re
    std = _re.compile(rf"^{_re.escape(str(root))}/(workcrews/[^/]+/[^/]+-exchange-[^/]+|exchange/[^/]+|integration/[^/]+)$")
    missing = [p for p in [host.Path(l.split()[0]) for l in host.git(repo, "worktree", "list").splitlines() if l.split()]
               if std.match(str(p)) and not (p / ".codegraph" / "codegraph.db").exists()]
    host.say(not missing, f"every standing worktree has a CodeGraph index",
        f"{len(missing)} without: codeteam-seed-index " + " ".join(str(p) for p in missing[:3]))

    # MCP
    mcp = repo / ".mcp.json"
    if mcp.exists():
        host.say("graft" not in mcp.read_text(), "repo .mcp.json has no graft", "remove the stray .mcp.json")
    v2 = m.get("v2", {})
    host.say(None, f"mcp_extra: {v2.get('mcp_extra') or 'none'}")

    # staff
    roles = [a.get("role") for a in m.get("assistants", [])]
    host.say("designer" in roles, "a designer", "add an assistant with role = \"designer\"")
    host.say(None, f"orchestrator {m.get('orc_model')}, lanes {m.get('lane_model')}")

    # branch flow v5 (Bob, 2026-11-06): a team with [land] enabled lands with codeteam-land
    land = m.get("land") or {}
    if land.get("enabled"):
        hook = host.git(repo, "config", "--get", "hook.codeteam-land.command")
        # Same default as share/codeteam_jj_history.py's codeteam_jj_history ("jj"); this tool does not load codeteam-land.
        if land.get("history", "jj") == "ccwuji":  # SPEC v5.5 §11 step 4 unsets the hook: Wuji's guard is the one guard
            host.say(not hook, "v5: no codeteam landing guard hook (Wuji's guard is the one guard)", "git config --unset "
                "hook.codeteam-land.event; git config --unset hook.codeteam-land.command (SPEC v5.5 §11 step 4)")
        else:
            host.say(bool(hook) and host.Path(hook).exists(), "v5: the landing guard hook is installed", "codeteam-land <m> install-hook")
            # This guard is a config hook (hook.<name>.command), which git runs from 2.54 on; an older git on the PATH
            # moves integration with no guard at all (2026-11-08: Homebrew's 2.53, first on every session's PATH).
            old_gits = []
            for g in dict.fromkeys(["/opt/homebrew/bin/git", "/usr/local/bin/git", "/usr/bin/git"]):
                if host.Path(g).exists():
                    v = host.re.search(r"(\d+)\.(\d+)", host.subprocess.run([g, "--version"], capture_output=True, text=True).stdout)
                    if v and (int(v.group(1)), int(v.group(2))) < (2, 54):
                        old_gits.append(f"{g} {v.group(0)}")
            host.say(not old_gits, "v5: every git on the PATH runs the guard (2.54+)", "upgrade: " + ", ".join(old_gits))
        for row in host.runner_checks(team, lambda label: host.subprocess.run(
                ["launchctl", "print", f"gui/{host.os.getuid()}/{label}"],
                capture_output=True, text=True).returncode == 0):
            host.say(*row)
        tier = "alphallm" if land.get("alphallm") else "validate" if land.get("validate") else "default local clone"
        host.say(True, f"v5: validation tier: {tier}")
        integ = land.get("integration") or (m.get("base") if m.get("mode") == "lab" else m.get("integration", "integration"))
        holders = [l for l in host.git(repo, "worktree", "list", "--porcelain").split("\n\n") if f"branch refs/heads/{integ}" in l]
        host.say(all(f"worktree {repo}" in h for h in holders), f"v5: {integ} is checked out nowhere but the base checkout")
        standing = [l for l in host.git(repo, "worktree", "list", "--porcelain").splitlines()
                    if l.startswith("branch refs/heads/" + m.get("lane_branch_prefix", "lane/"))]
        host.say(not standing, "v5: no standing lane worktrees", "codeteam-land <m> migrate retire")
    else:
        host.say(None, "branch flow: v2 (push-up)")

    # plugin and halt
    plug = host.HOME / ".config" / "herdr" / "plugins" / "config" / "codeteam.v2" / "teams.toml"
    host.say(f"teams/{team}.toml" in (plug.read_text() if plug.exists() else ""), "herdr plugin lists the team")
    host.say(None, "HALTED" if (home / "HALTED").exists() else "not halted")
