from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.manifest import reader
from dan.ports.session import CheckPorts
from dan.runtime.check_team.bundle_home import bundle_home


def check(ports: CheckPorts, team):
    # A manifest path (codeteam init passes its own, wherever it lives) names the team by its stem.
    if team.endswith(".toml"):
        mpath = ports.files.resolve(ports.expand(Path(team)))
        team = mpath.stem
    else:
        mpath = ports.root / "teams" / f"{team}.toml"
    print(f"== {team}", file=ports.stdout())
    if not ports.files.exists(mpath):
        say(ports, False, f"manifest {mpath}")
        return
    m = reader.loads(ports.files.read_text(mpath))
    env = m.get("env", {})
    repo = ports.expand(Path(m['repo']))
    # The same default as manifest/Team.py's root, so check-team looks where init built the team.
    root = Path(ports.files.expanduser(m.get("worktree_root") or f"~/devlop/{m['product']}-team"))
    home = root / "team"
    rust, swift = has_file(ports, repo, "Cargo.toml"), has_file(ports, repo, "Package.swift")
    say(ports, None, f"repo {repo} ({'rust ' if rust else ''}{'swift' if swift else ''}".strip() + ")")
    # The package rows (SPEC v5.5 §2, ZWT row).
    for row in ports.package_checks(repo, m.get("lanes", [])):
        say(ports, *row)

    # remotes
    for line in git(ports, repo, "remote", "-v").splitlines():
        url = line.split()[1]
        if "github" in url:
            say(ports, url.startswith("https://"), f"remote {line.split()[0]} {url}", "use https://github.com/... (gh)")
            break

    # build settings
    if rust:
        for k, v in (("CODETEAM_CARGO_TARGET", "1"), ("CODETEAM_WARM", "1"), ("CARGO_INCREMENTAL", "1"),
                     ("CARGO_PROFILE_DEV_DEBUG", "line-tables-only"), ("CARGO_PROFILE_TEST_DEBUG", "line-tables-only"),
                     ("CARGO_PROFILE_RELEASE_LTO", "false"), ("CARGO_PROFILE_RELEASE_CODEGEN_UNITS", "16")):
            say(ports, env.get(k) == v, f"[env] {k} = {v}", f"set it in teams/{team}.toml")
        say(ports, str(env.get("RUSTC_WRAPPER", "")).endswith("sccache-wt/sccache"), "[env] RUSTC_WRAPPER = sccache-wt",
            "codeteam/bin/sccache-wt/sccache")
    if swift:
        xc = env.get("MOOT_SWIFT_XCODE") == "1" or "swift-test-xcode" in str(env.get("ZONE_TEST_ONE_CMD", ""))
        say(ports, xc, "Swift builds through Xcode's compile cache (MOOT_SWIFT_XCODE=1 / swift-test-xcode)",
            "plain `swift test` rebuilds every package in every worktree")
        say(ports, env.get("MOOT_SWIFT_XCODE") == "1" or env.get("CODETEAM_WARM") == "1",
            "new worktrees are warmed (MOOT_SWIFT_XCODE=1 or CODETEAM_WARM=1)")
    say(ports, bool(env.get("CLAUDE_AUTOCOMPACT_PCT_OVERRIDE")), "[env] CLAUDE_AUTOCOMPACT_PCT_OVERRIDE")

    # build output ignored
    common = Path(git(ports, repo, "rev-parse", "--path-format=absolute", "--git-common-dir") or repo / ".git")
    ignored = ports.files.read_text(repo / '.gitignore') if ports.files.exists(repo / '.gitignore') else ""
    ignored += ports.files.read_text(common / 'info' / 'exclude') if ports.files.exists(common / 'info' / 'exclude') else ""
    for d in (["cargo-target"] if rust else []) + ([".build"] if swift else []):
        say(ports, d in ignored, f"{d}/ ignored by git", "add it to the repo's info/exclude")
    for row in ports.record_ignore_checks(
            lambda name: ports.proc.run(['git', '-C', str(repo), 'check-ignore', '-q', name], capture="inherit", stdin=None).returncode == 0):
        say(ports, *row)

    # make targets (codeteam's zone.mk is loaded through MAKEFILES)
    mk = dict(ports.env, MAKEFILES=str(ports.root / "zone" / "zone.mk"), CODETEAM_HOME=str(ports.root))
    for tgt, extra in (("zone-test-one", ["DIR=."]), ("zone-test-status", []), ("zone-clean", []), ("warm", [])):
        r = ports.proc.capture(['make', '-n', '-C', str(repo), tgt, *extra], env=mk)
        say(ports, r.returncode == 0 or "No rule" not in r.stderr, f"make {tgt}", (r.stderr.strip().splitlines() or [""])[-1][:100])
    r = ports.proc.capture(['make', '-n', '-C', str(repo), 'check'], env=mk)
    say(ports, True if "No rule" not in r.stderr else None, "make check (the quick type-check)",
        "none: the push gate is the manifest's `gate`")

    prod = ports.catalog / "products" / team
    say(ports, ports.files.exists(prod / 'product.toml'), f"catalog product products/{team}")
    pmd = prod / "rules" / "product.md"
    text = ports.files.read_text(pmd) if ports.files.exists(pmd) else ""
    say(ports, "Test calls" in text, "product.md has a Test calls table")
    say(ports, "whole zone" in text.lower(), "product.md has a whole-zone row", "one call per port for a whole zone")
    claude = home / "claude"
    if ports.files.exists(claude / "catalog.json"):
        for row in bundle_home(ports.files, claude):
            say(ports, *row)
    else:
        agents = claude / "agents"
        first = next(iter(sorted(ports.files.glob(agents, '*.md'))), None) if ports.files.exists(agents) else None
        link = ports.files.link_target(first) if first and ports.files.is_link(first) else ""
        say(ports, f"v4/build/{team}" in link, "team/claude/agents link to the v4 build", f"generate.py {team} --install")
        skills = claude / "skills"
        for sk in ("refocus", "zone-tests", "codegraph"):
            say(ports, ports.files.exists(skills / sk / 'SKILL.md'), f"skill {sk} installed")
        say(ports, ports.files.exists(claude / 'hooks' / 'capture-metrics.sh'), "hooks/capture-metrics.sh (status line)")
        say(ports, ports.files.exists(claude / 'commands' / 'prepare-for-compact.md'), "commands/prepare-for-compact.md")
        codegraph = skills / 'codegraph' / 'SKILL.md'
        if ports.files.exists(codegraph):
            say(ports, ports.files.read_bytes(codegraph) == ports.files.read_bytes(ports.catalog / 'skills' / 'codegraph' / 'SKILL.md'),
                "codegraph skill matches the catalog", f"generate.py {team} --install")

    # MCP
    mcp = repo / ".mcp.json"
    if ports.files.exists(mcp):
        say(ports, "graft" not in ports.files.read_text(mcp), "repo .mcp.json has no graft", "remove the stray .mcp.json")
    v2 = m.get("v2", {})
    say(ports, None, f"mcp_extra: {v2.get('mcp_extra') or 'none'}")

    # staff
    roles = [a.get("role") for a in m.get("assistants", [])]
    say(ports, "designer" in roles, "a designer", "add an assistant with role = \"designer\"")
    say(ports, None, f"orchestrator {m.get('orc_model')}, lanes {m.get('lane_model')}")

    # branch flow v5 (Bob, 2026-11-06): a team with [land] enabled lands with codeteam-land
    land = m.get("land") or {}
    if land.get("enabled"):
        hook = git(ports, repo, "config", "--get", "hook.codeteam-land.command")
        # SPEC v5.5 §11 step 4 unsets the hook: Wuji's guard is the one guard.
        say(ports, not hook, "v5: no codeteam landing guard hook (Wuji's guard is the one guard)", "git config --unset "
            "hook.codeteam-land.event; git config --unset hook.codeteam-land.command (SPEC v5.5 §11 step 4)")
        # Land names its runners after the manifest's stem with its link followed (teams/jin-team.toml -> jin.toml).
        for row in runner_checks(ports.files.resolve(mpath).stem, lambda label: ports.proc.capture(['launchctl', 'print', f'gui/{ports.uid}/{label}']).returncode == 0):
            say(ports, *row)
        tier = "alphallm" if land.get("alphallm") else "validate" if land.get("validate") else "default local clone"
        say(ports, True, f"v5: validation tier: {tier}")
        integ = land.get("integration") or (m.get("base") if m.get("mode") == "lab" else m.get("integration", "integration"))
        holders = [l for l in git(ports, repo, "worktree", "list", "--porcelain").split("\n\n") if f"branch refs/heads/{integ}" in l]
        say(ports, all(f"worktree {repo}" in h for h in holders), f"v5: {integ} is checked out nowhere but the base checkout")
        standing = [l for l in git(ports, repo, "worktree", "list", "--porcelain").splitlines()
                    if l.startswith("branch refs/heads/" + m.get("lane_branch_prefix", "lane/"))]
        say(ports, not standing, "v5: no standing lane worktrees", "codeteam-land <m> migrate retire")
    else:
        say(ports, None, "branch flow: v2 (push-up)")

    # plugin and halt
    plug = ports.home / ".config" / "herdr" / "plugins" / "config" / "codeteam.v2" / "teams.toml"
    say(ports, f"teams/{team}.toml" in (ports.files.read_text(plug) if ports.files.exists(plug) else ""), "herdr plugin lists the team")
    say(ports, None, "HALTED" if ports.files.exists(home / 'HALTED') else "not halted")


def git(ports: CheckPorts, repo, *a):
    return ports.proc.capture(['git', '-C', str(repo), *a]).stdout.strip()


def has_file(ports: CheckPorts, repo, name):
    out = git(ports, repo, "ls-files", f"*{name}", name)
    return bool(out)


def runner_checks(team: str, running: Callable[[str], bool]) -> list[tuple[bool, str, str]]:
    from dan.model.jobs import OLD_PREFIX as OLD_LABEL_PREFIX
    from dan.model.jobs import PREFIX as LABEL_PREFIX
    # The new label is asked first: when a runner is installed under both, the com.codeteam one is the one taken
    # (SPEC-launchd-labels §2.2); the old label is asked only when the new one is not loaded.
    return [
        (running(f"{LABEL_PREFIX}.codeteam-{runner}.{team}") or running(f"{OLD_LABEL_PREFIX}.codeteam-{runner}.{team}"),
         f"v5: {command} runs (launchd)", "codeteam-land <m> service install")
        for runner, command in (("land", "queue-run"), ("recheck", "recheck-run"), ("validate", "validate-run"))
    ]


def say(ports: CheckPorts, ok, what, hint=""):
    tag = {True: "PASS", False: "FIX ", None: "INFO"}[ok]
    if ok is False:
        ports.failure()  # the tool's count of FIX lines, which sets its exit code
    print(f"  {tag} {what}" + (f"  -> {hint}" if hint and ok is not True else ""), file=ports.stdout())
