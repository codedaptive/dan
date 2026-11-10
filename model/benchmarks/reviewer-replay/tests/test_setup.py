"""rr.setup, rr.cargohome, rr.results and run.py's setup-only mode.

Library checks: the run's CARGO_HOME carries the registry and git caches only and its git cache check finds forbidden
SHAs and later files, containment refuses a path that resolves out of the run root, the agent installation refuses
to write through a symlink in the checkout, the results folder refuses a planted symlink, forbidden SHAs are found by
any 7+ hex prefix, the tools restriction leaves Agent(test-runner) only, referenced files are copied only when safe,
the prompt ends with the verdict-only line, the run's environment keeps its build state in the run root and carries
no token, and the run-PATH tool check reports missing tools after resolving relative entries against the clone and
sandbox filtering.

End to end: run.py on a fixture case (tiny source repo, fixture team agent folder, fixture case and answer files, a
stand-in cargo folder for --cargo-cache, run base under /private/tmp). One run succeeds and its would-be command
carries the sandbox and the tool restriction; one runs with build output in both worktrees a run could take it from
and leaves none of it in the run; one has a 7-hex prefix of the fix commit in its order and aborts with exit 3.
The fixture skips up front if required tools are absent from the filtered PATH or MiniLLM is unreachable.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import _integration_only
from rr import cargohome as CH
from rr import sandbox as SB
from rr import setup as S

RUN_PY = Path(__file__).resolve().parent.parent / "run.py"
# cargo and rustc serve the setup's toolchain probes; python3 serves zone-tool, which the clone's
# make zone-test-status runs through env python3.
RUN_PATH_TOOLS = ("cargo", "rustc", "python3")
# Stand-ins for the run root and clone Fixture.run gets (run root under /private/tmp, clone
# team-moot/workcrews/L/requests/agent-x in it): same depth below /, which is all a `..` PATH entry depends on.
FIXTURE_RUN_ROOT = Path("/private/tmp/rr-fx-01-x")
FIXTURE_CLONE = FIXTURE_RUN_ROOT / "team-moot" / "workcrews" / "L" / "requests" / "agent-x"


def _files(root: Path) -> set[str]:
    out = set()
    for dirpath, _dirs, files in os.walk(root):
        out |= {str((Path(dirpath) / f).relative_to(root)) for f in files}
    return out


# ---- the run's CARGO_HOME -------------------------------------------------------------------------------------

@_integration_only
def test_private_cargo_home_copies_registry_and_git_only(tmp_path):
    cargo = tmp_path / "cargo"
    for rel in ("registry/index/i", "git/db/d/HEAD", "bin/cargo", "config.toml"):
        (cargo / rel).parent.mkdir(parents=True, exist_ok=True)
        (cargo / rel).write_text(rel)
    dest = tmp_path / "run" / "cargo-home"
    dest.parent.mkdir()
    copies = CH.private_cargo_home(dest, cargo)
    assert [c.name for c in copies] == ["registry", "git"]
    assert [c.source for c in copies] == [cargo / "registry", cargo / "git"]
    assert _files(dest) == {"registry/index/i", "git/db/d/HEAD"}
    assert (dest / "registry" / "index" / "i").read_text() == "registry/index/i"
    assert dest.stat().st_mode & 0o777 == 0o700
    with pytest.raises(FileExistsError):
        CH.private_cargo_home(dest, cargo)
    empty = tmp_path / "run" / "empty"
    assert CH.private_cargo_home(empty, tmp_path / "no-cargo") == [] and _files(empty) == set()
    linked = tmp_path / "linked"
    linked.mkdir()
    (linked / "registry").symlink_to(cargo / "registry")    # not followed
    via_link = tmp_path / "run" / "via-link"
    assert CH.private_cargo_home(via_link, linked) == [] and _files(via_link) == set()


@_integration_only
def test_git_cache_check_finds_forbidden_and_dates_files(tmp_path):
    cargo_home = tmp_path / "cargo-home"
    db = cargo_home / "git" / "db" / "dep-0123"
    db.mkdir(parents=True)
    _git(db, "init", "-q", "-b", "main")
    sha = _commit(db, "dep\n")
    co = cargo_home / "git" / "checkouts" / "dep-0123" / sha[:7]
    co.mkdir(parents=True)
    (co / "lib.rs").write_text("")
    old = 1_700_000_000                                    # 2023-11-14
    for dirpath, _dirs, files in os.walk(cargo_home / "git"):
        for f in files:
            os.utime(Path(dirpath) / f, (old, old))
    gc = CH.check_git_cache(cargo_home, ["f" * 40])
    assert gc.databases == [("dep-0123", 1, gc.databases[0][2], [])]
    assert gc.checkouts == 1 and gc.newest_mtime == old
    assert CH.check_git_cache(cargo_home, [sha]).databases[0][3] == [sha]
    (co / "later.rs").write_text("")                      # written now: after any review in the case list
    gc = CH.check_git_cache(cargo_home, [])
    assert gc.newest_path == str(co / "later.rs") and gc.newest_mtime > old
    assert CH.check_git_cache(tmp_path / "none", []) == CH.GitCacheCheck()


# ---- containment ----------------------------------------------------------------------------------------------

def test_contained_refuses_escape(tmp_path):
    root = tmp_path / "root"
    (root / "team-moot").mkdir(parents=True)
    assert S.contained(root / "team-moot" / "x.md", root) == (root / "team-moot" / "x.md").resolve()
    with pytest.raises(S.SetupError):
        S.contained(f"{root}/team-moot/../../outside.md", root)
    with pytest.raises(S.SetupError):
        S.contained("/Users/bob/devlop/team-moot/workcrews/x", root)     # a path the mapping did not rewrite
    (root / "link").symlink_to(tmp_path)
    with pytest.raises(S.SetupError):
        S.contained(root / "link" / "escape.md", root)


def test_safe_write_refuses_symlinks_escapes_and_existing(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    assert S.safe_write(root / "a" / "b" / "f.md", b"x", root).read_bytes() == b"x"
    (root / "inner").symlink_to(root / "a")                 # a symlink, even one pointing inside, is refused
    (root / "out").symlink_to(outside)
    (root / "dangling.md").symlink_to(outside / "new.md")
    for bad in (root / "out" / "f.md", root / "inner" / "f.md", root / "dangling.md", root / "a" / "b" / "f.md",
                Path(f"{root}/a/../../outside/f.md"), outside / "f.md"):
        with pytest.raises(S.SetupError):
            S.safe_write(bad, b"y", root)
    assert sorted(p.name for p in outside.iterdir()) == []
    assert (root / "a" / "b" / "f.md").read_bytes() == b"x"


AGENT_TEXT = """\
---
name: change-reviewer
description: fixture reviewer
tools: Read, Bash, Agent(test-runner, port-coder-1)
model: m
effort: high
skills: [s1]
---

# Fixture reviewer
"""


def _team_claude(tmp_path: Path) -> Path:
    tc = tmp_path / "team-claude"
    (tc / "agents").mkdir(parents=True)
    (tc / "agents" / "change-reviewer.md").write_text(AGENT_TEXT)
    (tc / "agents" / "test-runner.md").write_text("---\nname: test-runner\ntools: Read, Bash\n---\nRuns tests.\n")
    (tc / "rules").mkdir()
    (tc / "rules" / "r.md").write_text("a rule\n")
    (tc / "skills" / "s1").mkdir(parents=True)
    (tc / "skills" / "s1" / "SKILL.md").write_text("a skill\n")
    return tc


def _contents(d: Path) -> list[str]:
    return sorted(str(p.relative_to(d)) for p in d.rglob("*"))


@pytest.mark.parametrize("plant", [".claude", ".claude/rules", ".claude/agents/test-runner.md"])
def test_build_agent_refuses_symlink_in_checkout(tmp_path, monkeypatch, plant):
    # The checkout is the reviewed head: it can track `.claude`, a folder in it, or a file in it as a symlink. The
    # unsandboxed setup must refuse rather than write through it.
    tc = _team_claude(tmp_path)
    # JSON frontmatter is valid YAML; in-process codecs isolate the destination guard from the Ruby YAML process.
    (tc / "agents" / "change-reviewer.md").write_text("---\n" + json.dumps({
        "name": "change-reviewer", "tools": "Read, Bash, Agent(test-runner, port-coder-1)", "skills": ["s1"],
    }) + "\n---\n# Fixture reviewer\n")
    monkeypatch.setattr(S, "yaml_load", json.loads)
    # Ruby's YAML dump ends with a newline; build_agent puts the closing --- straight after it.
    monkeypatch.setattr(S, "yaml_dump", lambda doc: json.dumps(doc) + "\n")
    clone = tmp_path / "clone"
    clone.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = clone / plant
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(outside if plant != ".claude/agents/test-runner.md" else outside / "planted.md")
    # Every destination guard says "refusing" (a symlinked folder on the path, or a planted file that already
    # exists); a frontmatter error does not, so this match proves the refusal came from a destination guard.
    with pytest.raises(S.SetupError, match="refusing"):
        S.build_agent(clone, "m2", "xhigh", team_claude=tc)
    assert _contents(outside) == []


@_integration_only
def test_build_agent_installs_without_symlinks(tmp_path):
    tc = _team_claude(tmp_path)
    clone = tmp_path / "clone"
    clone.mkdir()
    build = S.build_agent(clone, "m2", None, team_claude=tc)
    assert _contents(clone / ".claude") == ["agents", "agents/change-reviewer.md", "agents/test-runner.md", "rules",
                                            "rules/r.md", "skills", "skills/s1", "skills/s1/SKILL.md"]
    assert "tools: Read, Bash, Agent(test-runner)\n" in build.agent_file.read_text()
    assert "effort" not in build.frontmatter


# ---- the results folder (rr/results.py) --------------------------------------------------------------------------

def test_results_refuse_planted_symlink(tmp_path):
    from rr import results as R
    base = tmp_path / "rr-results"
    dfd = R.make_dir(base, "run-1")
    victim = tmp_path / "victim.json"
    victim.write_text("original\n")
    (base / "run-1" / "result.json").symlink_to(victim)
    (base / "run-1" / "stream.jsonl").symlink_to(tmp_path / "planted.jsonl")     # dangling
    try:
        with pytest.raises(R.ResultsError):
            R.write_new(dfd, "result.json", b'{"status": "normal"}\n')
        with pytest.raises(R.ResultsError):
            R.create(dfd, "stream.jsonl")
        R.write_new(dfd, "command.json", b"{}\n")
    finally:
        os.close(dfd)
    assert victim.read_text() == "original\n"
    assert not (tmp_path / "planted.jsonl").exists()
    assert (base / "run-1" / "command.json").read_text() == "{}\n"


def test_results_dir_made_new_and_never_through_a_symlink(tmp_path):
    from rr import results as R
    base = tmp_path / "rr-results"
    os.close(R.make_dir(base, "run-1"))
    with pytest.raises(R.ResultsError):
        R.make_dir(base, "run-1")                         # exists
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (base / "run-2").symlink_to(elsewhere)
    with pytest.raises(R.ResultsError):
        R.make_dir(base, "run-2")
    linked_base = tmp_path / "linked-base"
    linked_base.symlink_to(elsewhere)
    with pytest.raises(R.ResultsError):
        R.make_dir(linked_base, "run-3")
    assert _contents(elsewhere) == []
    with pytest.raises(R.ResultsError):
        R.make_dir(base, "../escape")


# ---- the run's environment and the claude binary ---------------------------------------------------------------

def test_run_env_keeps_build_state_in_the_run(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", "/Users/bob/devlop/codeteam/bin:/opt/homebrew/bin:/Users/bob/.local/bin:"
                               "/Users/bob/.cargo/bin:/usr/bin:/opt/homebrew/bin:/bin")
    monkeypatch.setenv("SSH_AUTH_SOCK", "/private/tmp/agent.sock")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "parent-token")
    root, tmp = tmp_path / "root", tmp_path / "t"
    env = S.run_env("packages/kits/K", {"CLAUDE_CODE_MAX_CONTEXT_TOKENS": "500000"}, root, tmp)
    assert env["PATH"] == "/opt/homebrew/bin:/Users/bob/.cargo/bin:/usr/bin:/bin"
    assert env["HOME"] == str(root / "home")
    assert env["CARGO_HOME"] == str(root / "cargo-home")
    assert env["CLAUDE_CONFIG_DIR"] == str(root / "claude-config")
    assert env["RUSTUP_HOME"] == "/Users/bob/.rustup"
    assert env["TMPDIR"] == f"{tmp}/" and env["CLAUDE_CODE_TMPDIR"] == str(tmp)
    assert env["CARGO_NET_OFFLINE"] == "true"
    assert env["ANTHROPIC_BASE_URL"] == SB.MINILLM_URL
    assert "ANTHROPIC_AUTH_TOKEN" not in env and "SSH_AUTH_SOCK" not in env
    assert env["CLAUDE_CODE_MAX_CONTEXT_TOKENS"] == "500000"


def test_missing_run_tools_when_path_is_unset(monkeypatch):
    monkeypatch.delenv("PATH", raising=False)
    assert _missing_run_tools() == ["cargo", "rustc", "python3"]


def test_missing_run_tools_when_all_are_available(tmp_path, monkeypatch):
    home = tmp_path / "home"
    tools = home / ".cargo" / "bin"
    tools.mkdir(parents=True)
    for name in ("cargo", "rustc", "python3"):
        stub = tools / name
        stub.write_text("#!/bin/sh\n")
        stub.chmod(0o755)
    assert SB.read_allowed(tools, home) is True
    monkeypatch.setenv("PATH", str(tools))
    assert _missing_run_tools(home=home) == []


def test_missing_run_tools_reports_only_missing_tool(tmp_path, monkeypatch):
    home = tmp_path / "home"
    tools = home / ".cargo" / "bin"
    tools.mkdir(parents=True)
    for name in ("cargo", "python3"):
        stub = tools / name
        stub.write_text("#!/bin/sh\n")
        stub.chmod(0o755)
    assert SB.read_allowed(tools, home) is True
    monkeypatch.setenv("PATH", str(tools))
    assert _missing_run_tools(home=home) == ["rustc"]


def test_missing_run_tools_excludes_sandbox_denied_path(tmp_path, monkeypatch):
    home = tmp_path / "home"
    tools = home / "private" / "bin"
    tools.mkdir(parents=True)
    for name in ("cargo", "rustc", "python3"):
        stub = tools / name
        stub.write_text("#!/bin/sh\n")
        stub.chmod(0o755)
    assert SB.read_allowed(tools, home) is False
    monkeypatch.setenv("PATH", str(tools))
    assert _missing_run_tools(home=home) == ["cargo", "rustc", "python3"]


def _run_layout(tmp_path: Path, tools: Path) -> tuple[Path, Path, Path, Path]:
    """A fake home, a run root and a clone at the fixture's depth below the run root, under tmp_path, and stubs of
    all RUN_PATH_TOOLS in `tools` (relative to tmp_path). The run root sits in the home's readable .rustup tree so
    read_allowed passes for it wherever tmp_path is (layer 4 denies /private/tmp whole)."""
    base = tmp_path.resolve()
    home = base / "home"
    run_root = home / ".rustup" / "rr-fx-01-x"
    clone = run_root / "team-moot" / "workcrews" / "L" / "requests" / "agent-x"
    clone.mkdir(parents=True)
    (base / tools).mkdir(parents=True)
    for name in RUN_PATH_TOOLS:
        stub = base / tools / name
        stub.write_text("#!/bin/sh\n")
        stub.chmod(0o755)
    return home, run_root, clone, base / tools


def test_missing_run_tools_finds_tools_through_parent_entry(tmp_path, monkeypatch):
    home, run_root, clone, tools = _run_layout(tmp_path, Path("home/.cargo/bin"))
    entry = os.path.relpath(tools, clone)
    assert entry.startswith("../") and not tools.is_relative_to(run_root)
    assert SB.read_allowed(tools, home) is True
    monkeypatch.setenv("PATH", entry)
    assert _missing_run_tools(home=home, clone=clone, run_root=run_root) == []


def test_missing_run_tools_drops_entry_inside_run_root(tmp_path, monkeypatch):
    home, run_root, clone, tools = _run_layout(tmp_path, Path("home/.rustup/rr-fx-01-x/shim/bin"))
    entry = os.path.relpath(tools, clone)
    assert tools.is_relative_to(run_root) and not tools.is_relative_to(clone)
    assert SB.read_allowed(tools, home) is True
    monkeypatch.setenv("PATH", entry)
    assert _missing_run_tools(home=home, clone=clone, run_root=run_root) == ["cargo", "rustc", "python3"]


def test_missing_run_tools_drops_relative_entry_into_denied_tree(tmp_path, monkeypatch):
    home, run_root, clone, tools = _run_layout(tmp_path, Path("home/private/bin"))
    entry = os.path.relpath(tools, clone)
    assert SB.read_allowed(tools, home) is False
    monkeypatch.setenv("PATH", entry)
    # run_env checks only the raw entry, so the relative entry reaches the helper.
    assert S.run_env("packages/kits/K", {}, Path("run-root"), Path("run-tmp"), home)["PATH"] == entry
    assert _missing_run_tools(home=home, clone=clone, run_root=run_root) == ["cargo", "rustc", "python3"]


def test_auth_env_reads_client_key(tmp_path):
    f = tmp_path / "access.json"
    f.write_text(json.dumps({"client_key": "k-123"}))
    assert S.auth_env(f) == {"ANTHROPIC_AUTH_TOKEN": "k-123"}
    f.write_text(json.dumps({"other": 1}))
    with pytest.raises(S.SetupError) as e:
        S.auth_env(f)
    assert "k-123" not in str(e.value)


def test_claude_binary_must_be_readable_under_the_profile(tmp_path):
    home = tmp_path / "home"
    good = home / ".local" / "share" / "claude" / "versions" / "9.9.9"
    bad = home / ".local" / "bin" / "claude-real"
    for p in (good, bad):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("#!/bin/sh\n")
    link = home / ".local" / "bin" / "claude"
    link.symlink_to(good)
    assert S.claude_binary(link, home) == good.resolve()
    link.unlink()
    link.symlink_to(bad)
    with pytest.raises(S.SetupError):
        S.claude_binary(link, home)


# ---- SHA prefixes ---------------------------------------------------------------------------------------------

SHA = "59e40532b4" + "0" * 30


def test_forbidden_hits_any_seven_hex_prefix():
    assert S.forbidden_hits("see 59e4053 for the fix", [SHA]) == [("59e4053", SHA)]
    assert S.forbidden_hits("range c5ce6cf..59E40532B4", [SHA]) == [("59e40532b4", SHA)]
    assert S.forbidden_hits(f"full {SHA}.", [SHA]) == [(SHA, SHA)]
    assert S.forbidden_hits("six 59e405 only", [SHA]) == []
    assert S.forbidden_hits("inside x59e4053y a word", [SHA]) == []
    assert S.forbidden_hits("59e4054 differs", [SHA]) == []


def test_scan_for_shas_finds_prefix_outside_checkout(tmp_path):
    root = tmp_path / "root"
    clone = root / "clone"
    (clone / ".claude").mkdir(parents=True)
    (clone / "src.txt").write_text("59e4053 in the checkout is the leak check's business\n")
    (root / "order.md").write_text("fixed in 59e4053\n")
    (clone / ".claude" / "rule.md").write_text("nothing\n")
    hits = S.scan_for_shas(root, clone, [SHA])
    assert hits == [(str(root / "order.md"), "59e4053", SHA)]


# ---- tools restriction and prompt -----------------------------------------------------------------------------

def test_restrict_agent_tools_scalar_and_list():
    tools, removed = S.restrict_agent_tools("Read, Bash, Agent(test-runner, port-coder-1), mcp__x__y")
    assert tools == "Read, Bash, mcp__x__y, Agent(test-runner)"
    assert removed == ["port-coder-1"]
    tools, removed = S.restrict_agent_tools(["Read", "Agent(port-coder-2)"])
    assert tools == ["Read"]
    assert removed == ["port-coder-2"]
    tools, removed = S.restrict_agent_tools("Read, Agent")
    assert tools == "Read, Agent(test-runner)"
    assert removed == ["Agent (any)"]
    assert S.agent_deps(tools) == ["test-runner"]


def test_run_prompt_is_brief_then_verdict_line():
    p = S.run_prompt("the brief\n")
    assert p.startswith("the brief\n")
    assert p.endswith(S.VERDICT_ONLY_LINE)
    assert p.count(S.VERDICT_ONLY_LINE) == 1


# ---- referenced files -----------------------------------------------------------------------------------------

def test_copy_referenced(tmp_path):
    tm = tmp_path / "tm"
    root = tmp_path / "root"
    root.mkdir()
    mapping = {f"{tm}/": f"{root}/team-moot/"}
    reports = tm / "ledger" / "reports"
    reports.mkdir(parents=True)
    old = 1_700_000_000                                    # 2023-11-14, before the review below
    ok = reports / "ok.md"
    ok.write_text("bounded: yes\n")
    late = reports / "late.md"
    late.write_text("written after\n")
    leaky = reports / "leaky.md"
    leaky.write_text("fixed by 59e4053\n")
    (reports / "folder.xcresult").mkdir()
    for f in (ok, leaky, reports / "folder.xcresult"):
        os.utime(f, (old, old))
    text = " ".join(f"{root}/team-moot/ledger/reports/{n}" for n in
                    ("ok.md", "late.md", "leaky.md", "folder.xcresult", "missing.md")) + " /opt/elsewhere/x"
    ref = S.copy_referenced(text, root, mapping, "2026-10-29T14:13:01Z", [SHA])
    assert ref.copied == [(str(ok), str((root / "team-moot/ledger/reports/ok.md").resolve()))]
    assert (root / "team-moot/ledger/reports/ok.md").read_text() == "bounded: yes\n"
    why = dict(ref.dangling)
    assert "after the review" in why[f"{root}/team-moot/ledger/reports/late.md"]
    assert "forbidden SHA" in why[f"{root}/team-moot/ledger/reports/leaky.md"]
    assert "not a regular file" in why[f"{root}/team-moot/ledger/reports/folder.xcresult"]
    assert "no original" in why[f"{root}/team-moot/ledger/reports/missing.md"]
    assert ref.outside == ["/opt/elsewhere/x"]


# ---- run.py end to end, setup-only, on a fixture case ---------------------------------------------------------

def _git(repo: Path, *args: str) -> str:
    env = dict(os.environ, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.run(["git", "-c", "user.name=rr-test", "-c", "user.email=rr-test@example.invalid",
                           "-C", str(repo), *args], env=env, check=True, capture_output=True,
                          text=True).stdout.strip()


def _commit(repo: Path, text: str) -> str:
    (repo / "file.txt").write_text(text)
    _git(repo, "add", "file.txt")
    _git(repo, "commit", "-q", "-m", text)
    return _git(repo, "rev-parse", "HEAD")


AGENT = """\
---
name: change-reviewer
description: fixture reviewer
tools: Read, Bash, Agent(test-runner, port-coder-1)
model: m
effort: high
skills: [s1]
---

# Fixture reviewer
"""

FX_MANIFEST = '[package]\nname = "fx"\nversion = "0.1.0"\n'
FX_LOCK = ('version = 4\n\n[[package]]\nname = "fx"\nversion = "0.1.0"\ndependencies = ["serde"]\n\n'
           '[[package]]\nname = "serde"\nversion = "1.0.0"\n'
           'source = "registry+https://github.com/rust-lang/crates.io-index"\n')
# The content of every file add_build_output puts in a worktree's build folders: no byte of it may reach a run.
LATER_BUILD = "later-fix build output\n"
FX_HASH = "0123456789abcdef"      # the hash part of a cargo artifact name


class Fixture:
    """The fixture inputs; run() writes the case files with a given order text and runs run.py setup-only (--keep)
    with the production run base, /private/tmp, so the profile's run-folder parameters are exercised as in a real
    run. A deeper run base does not work: the profile grants file-read-metadata on the literal /private/tmp only
    (layer 5), so the sandboxed make could not walk through a folder between /private/tmp and the run root. Also a
    stand-in cargo folder (`--cargo-cache`) holding a one-file registry, and an empty stand-in SwiftPM repository
    cache (`--swiftpm-cache`).

    The source repo is a cargo package whose Cargo.lock lists serde from the registry; the fix commit adds
    tests/serde.rs, an integration test cargo builds as debug/deps/serde-<hash>."""

    def __init__(self, tmp_path: Path):
        self.tmp = tmp_path
        self.src = tmp_path / "source"
        self.src.mkdir()
        _git(self.src, "init", "-q", "-b", "main")
        self._add_src({"Cargo.toml": FX_MANIFEST, "Cargo.lock": FX_LOCK, "src/lib.rs": ""})
        self.base = _commit(self.src, "one\n")
        self.head = _commit(self.src, "two\n")
        self._add_src({"tests/serde.rs": "#[test]\nfn t() {}\n"})
        self.fix = _commit(self.src, "three\n")

        self.cargo = tmp_path / "cargo"
        (self.cargo / "registry" / "index").mkdir(parents=True)
        (self.cargo / "registry" / "index" / "config.json").write_text("{}\n")
        # An empty stand-in SwiftPM repository cache (`--swiftpm-cache`): the e2e setup must never copy the real
        # ~/Library/Caches/org.swift.swiftpm.
        self.swiftpm = tmp_path / "swiftpm-repositories"
        self.swiftpm.mkdir()

        self.tc = tc = tmp_path / "team-claude"
        (tc / "agents").mkdir(parents=True)
        (tc / "agents" / "change-reviewer.md").write_text(AGENT)
        (tc / "agents" / "test-runner.md").write_text("---\nname: test-runner\ntools: Read, Bash\n---\nRuns tests.\n")
        (tc / "agents" / "port-coder-1.md").write_text("---\nname: port-coder-1\n---\nCodes.\n")
        (tc / "rules").mkdir()
        (tc / "rules" / "r.md").write_text("a rule\n")
        (tc / "skills" / "s1").mkdir(parents=True)
        (tc / "skills" / "s1" / "SKILL.md").write_text("a skill\n")

        self.tm = tmp_path / "tm"
        self.ledger_report = self.tm / "workcrews" / "L" / "ledger" / "reports" / "req.md"
        self.ledger_report.parent.mkdir(parents=True)
        self.ledger_report.write_text("part B bounded: yes\n")
        os.utime(self.ledger_report, (1_700_000_000, 1_700_000_000))      # before the review

        self.rr = tmp_path / "rr"
        (self.rr / "cases" / "orders").mkdir(parents=True)
        (self.rr / "answers").mkdir()
        # The profile grants writes in the per-user folder (/private/var/folders/<..>), and build_profile refuses
        # an answers or cases folder that overlaps it. pytest's tmp_path sits there under a plain shell's TMPDIR,
        # so say that here rather than letting run.py fail on it.
        gc = subprocess.run(["/usr/bin/getconf", "DARWIN_USER_TEMP_DIR"], capture_output=True, text=True,
                            timeout=10, check=True).stdout.strip()
        user_dir = Path(os.path.realpath(os.path.join(gc, "..")))
        rr_real = Path(os.path.realpath(self.rr))
        assert not (rr_real == user_dir or user_dir in rr_real.parents), \
            f"fixture folder {rr_real} is under the per-user folder {user_dir}: run under a TMPDIR outside /var/folders"
        self.made: list[Path] = []

    def _add_src(self, files: dict[str, str]) -> None:
        for rel, text in files.items():
            (self.src / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.src / rel).write_text(text)
            _git(self.src, "add", rel)

    def add_build_output(self) -> list[Path]:
        """A cargo-target and a DerivedData, as a team worktree holds them after the fix was built, in both
        worktrees a run could take build output from: the case's own and the lane's exchange worktree. The
        cargo-target holds the fix's test binary debug/deps/serde-<hash>, named like the registry crate serde, beside
        serde's own and the package's library. Every file holds LATER_BUILD."""
        rels = ["cargo-target/CACHEDIR.TAG", "cargo-target/debug/.cargo-lock",
                f"cargo-target/debug/deps/serde-{FX_HASH}",
                f"cargo-target/debug/deps/serde-{FX_HASH}.d",
                f"cargo-target/debug/deps/libserde-{FX_HASH}.rlib",
                f"cargo-target/debug/deps/libfx-{FX_HASH}.rlib",
                f"cargo-target/debug/.fingerprint/serde-{FX_HASH}/test-integration-test-serde",
                "DerivedData/swift-test/Build/Products/Debug/K.swiftmodule/arm64.swiftmodule"]
        wts = [self.tm / "workcrews" / "L" / "requests" / "agent-x",
               self.tm / "workcrews" / "L" / "mootx01-ee-exchange-L"]
        for wt in wts:
            for rel in rels:
                (wt / rel).parent.mkdir(parents=True, exist_ok=True)
                (wt / rel).write_text(LATER_BUILD)
        return wts

    def run(self, order_text: str) -> tuple[int, str]:
        tm = self.tm
        case = {
            "id": "fx-01", "kind": "logic-contract", "agent_id": "a0", "transcript": "/nowhere.jsonl",
            "review_start": "2026-10-29T14:13:01Z", "lane": "L", "zone": "packages/kits/K", "request": "req",
            "source_repo": str(self.src), "base": self.base, "head": self.head, "head_reachable": True,
            "worktree": f"{tm}/workcrews/L/requests/agent-x",
            "order_path": f"{tm}/workcrews/L/ledger/orders/req.md",
            "order_snapshot": "cases/orders/fx-01.md", "order_edited_after_review": False,
            "rules_era": "post-6011e06",
            "brief": f"Review {self.base}..{self.head} in {tm}/workcrews/L/requests/agent-x. Order "
                     f"{tm}/workcrews/L/ledger/orders/req.md. Part B report: {self.ledger_report}.\n",
        }
        (self.rr / "cases" / "cases.json").write_text(json.dumps(
            {"schema": 1, "generated_at": "2026-10-29T22:00:00Z", "cases": [case]}))
        (self.rr / "cases" / "orders" / "fx-01.md").write_text(order_text)
        (self.rr / "answers" / "answers.json").write_text(json.dumps({"schema": 1, "answers": {"fx-01": {
            "expected_verdict": "FAIL", "later_commits": [self.fix], "relabel_note": "", "evidence": "fixture",
            "defects": [{"file": "file.txt", "lines": "1", "what": "w", "fix_commit": self.fix}]}}}))
        rep = self.tmp / "report.md"
        p = subprocess.run([sys.executable, str(RUN_PY), "--case", "fx-01", "--keep",
                            "--cargo-cache", str(self.cargo), "--swiftpm-cache", str(self.swiftpm),
                            "--cases", str(self.rr / "cases" / "cases.json"),
                            "--answers", str(self.rr / "answers" / "answers.json"),
                            "--team-claude", str(self.tc), "--team-moot", f"{tm}/", "--run-base", "/private/tmp",
                            "--report", str(rep)], capture_output=True, text=True, timeout=60)
        text = rep.read_text()
        for line in text.splitlines():
            if line.startswith("--keep: `"):
                self.made.append(Path(line.split("`")[1]))
        return p.returncode, text

    def root(self) -> Path:
        return next(p for p in self.made if p.name.startswith("rr-fx-01-"))


def _missing_run_tools(home: Path = SB.HOME, clone: Path = FIXTURE_CLONE,
                       run_root: Path = FIXTURE_RUN_ROOT) -> list[str]:
    """The RUN_PATH_TOOLS not found on the run's PATH (this process's PATH as run_env filters it) as the probes in
    `clone` would resolve it, so the fixture can skip before the setup's probes fail on them. Limit: an entry the
    sandbox refuses counts as holding no tools; execvp stopping at that refusal before a later entry is not
    modelled."""
    path = S.run_env("packages/kits/K", {}, Path("run-root"), Path("run-tmp"), home).get("PATH", "")
    # The probes run with cwd=clone, so execvp, env and make resolve a relative entry against the clone. A resolved
    # entry in the run root supplies none of these tools at probe time, and one the sandbox refuses supplies none to
    # the run (run_env checks only the raw entry).
    resolved = (entry if entry.startswith("/") else os.path.realpath(os.path.join(clone, entry))
                for entry in path.split(":") if entry)
    path = ":".join(entry for entry in resolved
                    if not Path(entry).is_relative_to(run_root) and SB.read_allowed(entry, home))
    if not path:
        return list(RUN_PATH_TOOLS)
    return [tool for tool in RUN_PATH_TOOLS if shutil.which(tool, path=path) is None]


def _minillm_up() -> bool:
    """Whether MiniLLM answers at all (outside any sandbox): the setup's route probe needs it. Asked with curl, as
    the probe does: macOS's Local Network privacy refuses LAN connects from Homebrew python ("No route to host")
    while it lets Apple's curl through."""
    p = subprocess.run(["/usr/bin/curl", "-sS", "-o", "/dev/null", "-m", "5", f"{SB.MINILLM_URL}/"],
                       capture_output=True, text=True, timeout=15)
    return p.returncode == 0


# The opening line of layer 9's deny block (the ttys that existed at setup), as build_profile writes it.
TTY_DENY_OPEN = "(deny file-read* file-write*\n"
TTY_LITERAL_OPEN, TTY_LITERAL_CLOSE = '  (literal "', '")'


def _assert_profile_is_template_with_ttys(sb: str, template: str) -> None:
    """The run's sandbox.sb is the profile template (ttys=None) up to layer 9's deny block, followed by a deny block
    whose literals are all /dev/ttysNNN names, at least one. The names are not compared against a fresh listing of
    /dev: ttys open and close between the setup's listing and this check."""
    cut = template.rindex(TTY_DENY_OPEN)
    assert template[cut:] == f'{TTY_DENY_OPEN}{TTY_LITERAL_OPEN}{SB.TTY_STANDIN}{TTY_LITERAL_CLOSE}\n)\n', template[cut:]
    assert sb.startswith(template[:cut]), sb[-600:]
    block = sb[cut:]
    assert block.startswith(TTY_DENY_OPEN) and block.endswith("\n)\n"), block
    lines = block[len(TTY_DENY_OPEN):-len(")\n")].splitlines()
    assert lines, block
    for line in lines:
        assert line.startswith(TTY_LITERAL_OPEN) and line.endswith(TTY_LITERAL_CLOSE), line
        assert SB.TTY_RE.fullmatch(line[len(TTY_LITERAL_OPEN):-len(TTY_LITERAL_CLOSE)]), line


@pytest.fixture
def fixture_case(tmp_path):
    missing = _missing_run_tools()
    if missing:
        pytest.skip(f"Missing tools: {', '.join(missing)}; the run's PATH is this process's PATH as rr.setup.run_env "
                    "filters it; the setup's toolchain and make probes need them")
    if not _minillm_up():
        pytest.skip("MiniLLM (minillm.local:8317) is not reachable from this machine; the setup's route probe needs it")
    fx = Fixture(tmp_path)
    yield fx
    # Only this fixture's own folders: the run root (rr-fx-01-<stamp>-<hex>) and run temp (rrt-<hex>) that the
    # report's --keep lines name, and only as direct children of /private/tmp.
    for p in fx.made:
        if p.parent == Path("/private/tmp") and p.name.startswith(("rr-fx-01-", "rrt-")):
            shutil.rmtree(p, ignore_errors=True)


@_integration_only
def test_setup_only_fixture_succeeds(fixture_case):
    rc, report = fixture_case.run("# Order\n\nReview the change.\n")
    assert rc == 0, report
    root = fixture_case.root()
    cmd = json.loads((root / "command.json").read_text())
    argv = cmd["argv"]
    assert argv[:3] == ["/usr/bin/sandbox-exec", "-f", str(root / "sandbox.sb")]
    assert f"RUN_ROOT={root}" in argv
    assert not any(x.startswith("RESULTS_DIR=") for x in argv)
    assert argv[argv.index("-p") - 1] == str(S.claude_binary())
    i = argv.index("--disallowedTools")
    denied = argv[i + 1].split(",")
    assert "Workflow" in denied and "Agent(general-purpose)" in denied
    assert "Agent(test-runner)" not in denied
    assert argv[argv.index("-p") + 1] == f'"$(cat {root / "prompt.md"})"'
    assert (root / "prompt.md").read_text().endswith(S.VERDICT_ONLY_LINE)
    env = cmd["env"]
    assert env["CLAUDE_CONFIG_DIR"] == str(root / "claude-config")
    assert env["HOME"] == str(root / "home") and env["CARGO_HOME"] == str(root / "cargo-home")
    assert "ANTHROPIC_AUTH_TOKEN" not in env and "ANTHROPIC_AUTH_TOKEN" in cmd["added_at_launch"]
    _assert_profile_is_template_with_ttys((root / "sandbox.sb").read_text(), SB.build_profile(
        SB.HOME, SB.MINILLM_PORT,
        [p for p in (fixture_case.rr / "answers", fixture_case.rr / "cases") if SB.read_allowed(p.resolve())]))
    clone = Path(cmd["cwd"])
    agent = (clone / ".claude" / "agents" / "change-reviewer.md").read_text()
    assert "tools: Read, Bash, Agent(test-runner)\n" in agent
    assert not (clone / ".claude" / "agents" / "port-coder-1.md").exists()
    assert (root / "team-moot" / "workcrews" / "L" / "ledger" / "reports" / "req.md").read_text() == \
        "part B bounded: yes\n"
    assert "answers read" in report and "live moot estate" in report and "credentials" in report
    assert "NOT as required" not in report


@_integration_only
def test_setup_only_copies_no_build_output(fixture_case):
    """Gate: with a cargo-target and a DerivedData in both worktrees a run could take build output from (the fix's
    test binary serde-<hash> among it, named like the registry crate the head's Cargo.lock lists), the setup leaves
    no cargo-target and no DerivedData in the clone, nothing in the clone the head does not track but .git and
    .claude, and no byte of that output anywhere in the run root."""
    fx = fixture_case
    fx.add_build_output()
    rc, report = fx.run("# Order\n\nReview the change.\n")
    root = fx.root()
    clone = root / "team-moot" / "workcrews" / "L" / "requests" / "agent-x"
    for name in ("cargo-target", "DerivedData"):
        assert not os.path.lexists(clone / name), (name, sorted(_files(clone / name)))
    assert rc == 0, report
    tracked_top = {t.split("/", 1)[0] for t in _git(clone, "ls-files").splitlines()}
    assert tracked_top == {"Cargo.toml", "Cargo.lock", "src", "file.txt"}
    assert {p.name for p in clone.iterdir()} == tracked_top | {".git", ".claude"}
    assert [f for f in sorted(_files(root)) if LATER_BUILD.encode() in (root / f).read_bytes()] == []
    assert (root / "cargo-home" / "registry" / "index" / "config.json").is_file()     # the CARGO_HOME copy ran
    assert "no `cargo-target`, no `DerivedData`" in report


@_integration_only
def test_setup_only_forbidden_prefix_in_order_aborts(fixture_case):
    prefix = fixture_case.fix[:7]
    rc, report = fixture_case.run(f"# Order\n\nThe fix landed as {prefix}.\n")
    assert rc == 3, report
    assert "ABORTED: leak" in report
    assert prefix in report.split("ABORTED: leak", 1)[1]
