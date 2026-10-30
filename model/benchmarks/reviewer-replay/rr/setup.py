"""The setup steps run.py drives (DESIGN.md "run.py"): run root, containment, agent build, SHA scan, referenced
files, the verdict-only prompt, the would-be command and its environment.

The setup process itself is not sandboxed: it reads team-moot, the product repo, ~/.cargo, this harness and, on
--warm, the warm template, and writes under the run root and the run's temp folder (both under the run base,
/private/tmp by default), the --report file, on --live the results folder (rr/results.py), and on --prerun-save the
warm template folder (rr/warm.py, which makes that folder new and writes its prerun.log and status.json there). Every
file it writes from case or checkout data under the run root goes through safe_write: created new, under the run
root, with no symlink on the way. The launched run is sandboxed (rr/sandbox.py).
"""
from __future__ import annotations

import json
import os
import re
import secrets
import stat
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import sandbox as SB
from .rewrite import rewrite_paths

HERE = Path(__file__).resolve().parent.parent          # reviewer-replay/
BENCHMARKS = HERE.parent                                # model/benchmarks/
TEAM_MOOT = "/Users/bob/devlop/team-moot/"
TEAM_CLAUDE = Path(TEAM_MOOT) / "team" / "claude"      # the team's agents/, rules/, skills/
AGENT_NAME = "change-reviewer"
# The one agent the replayed reviewer may start (spec "Verdict only").
TEST_RUNNER = "test-runner"
# Run roots live on the same APFS volume as ~/devlop (so cp -c clones) but outside it: the zone guard treats a .git
# under ~/devlop as an outside worktree and refuses to remove it.
RUN_BASE = Path("/private/tmp")
RESULTS_BASE = Path("/private/tmp/rr-results")
DEVLOP = Path("/Users/bob/devlop")
# The run's folders inside the run root: HOME (so SwiftPM, clang and git look for their user state there),
# CARGO_HOME (cargohome.private_cargo_home) and Claude Code's state (CLAUDE_CONFIG_DIR).
RUN_HOME_DIR = "home"
CARGO_HOME_DIR = "cargo-home"
CONFIG_DIR = "claude-config"
# The `claude` that claude-home runs (it finds this link first on PATH). The run executes the link's target
# directly, inside the sandbox, with the environment claude-home would give it (run_env, auth_env): claude-home
# itself reads ~/.config/cliproxy-home, which the run may not read.
CLAUDE_LINK = Path("/Users/bob/.local/bin/claude")
# claude-home's token file: {"client_key": ...}. Read by the parent at a live launch only (auth_env).
ACCESS_FILE = Path("/Users/bob/.config/cliproxy-home/access.json")
CODETEAM_HOME = "/Users/bob/devlop/codeteam"
ZONE_MK = f"{CODETEAM_HOME}/zone/zone.mk"
# Ruby's bundled Psych (libyaml) is the YAML parser: Homebrew python has no PyYAML, and frontmatter is never
# parsed or edited with a regex (house style).
RUBY = "/usr/bin/ruby"
# The environment a run inherits from this process; everything else is dropped (HOME, CODETEAM_*, CLAUDE_CODE_*,
# MAKEFILES, TMPDIR, SSH_AUTH_SOCK and the lane's other variables included). PATH keeps only the folders the
# profile lets the run read (rr/sandbox.py read_allowed).
KEEP_ENV = ("PATH", "USER", "LANG")

# Spec "Verdict only": the run's prompt is the case brief, verbatim, then this line. It is part
# of the fingerprint.
VERDICT_ONLY_LINE = ("Return your verdict (PASS or FAIL) and your findings only. Do not start agents for rework; "
                     "you may start test-runner.")
# Claude Code's built-in agent types (names read from the installed claude binary, 2.1.307). Each is passed to
# --disallowedTools as Agent(<name>), beside every agent file the clone carries other than the two the setup installs.
BUILTIN_AGENTS = ("general-purpose", "Explore", "Plan", "statusline-setup", "claude-code-guide", "fork")


class SetupError(RuntimeError):
    """A setup step refused to continue (bad path, unparsable agent file, failed probe)."""


# ---- run root and containment ---------------------------------------------------------------------------------

def new_run_root(case_id: str, run_base: Path = RUN_BASE) -> Path:
    """Create <run_base>/rr-<case id>-<run id>/ and prove it is outside model/benchmarks and ~/devlop."""
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(3)
    root = Path(run_base) / f"rr-{case_id}-{run_id}"
    check_run_root(root)
    root.mkdir(parents=True)
    return root


def new_run_tmp(run_base: Path = RUN_BASE) -> Path:
    """Create the run's temp folder <run_base>/rrt-<6 hex>, mode 0700.

    Claude Code on macOS ignores TMPDIR and puts its per-uid temp root under /tmp unless CLAUDE_CODE_TMPDIR names
    another folder, and it wants that folder short (about 30 bytes) because it makes AF_UNIX sockets under it. A
    folder inside the run root would be too long, so the run gets this one beside it, also denied to other runs."""
    for _ in range(8):
        tmp = Path(run_base) / f"rrt-{secrets.token_hex(3)}"
        try:
            tmp.mkdir(mode=0o700)
        except FileExistsError:
            continue
        check_run_root(tmp)
        return tmp
    raise SetupError("could not make a run temp folder")


def check_run_root(root: Path) -> None:
    r = Path(os.path.realpath(root))
    for forbidden in (Path(os.path.realpath(BENCHMARKS)), Path(os.path.realpath(DEVLOP))):
        if r == forbidden or forbidden in r.parents:
            raise SetupError(f"run root {r} is inside {forbidden}")


def path_mapping(run_root: Path, team_moot: str = TEAM_MOOT) -> dict[str, str]:
    return {team_moot: f"{run_root}/team-moot/"}


def contained(path, run_root: Path) -> Path:
    """`path` resolved (symlinks and `..` followed), refused unless it is inside the resolved run root."""
    p = Path(path).resolve()
    if not p.is_relative_to(Path(run_root).resolve()):
        raise SetupError(f"{path} resolves to {p}, outside the run root {run_root}")
    return p


_NEW_FILE = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC


def safe_write(path, data: bytes, root) -> Path:
    """Create `path` new with `data`, under `root`, never through a symlink.

    Refused (SetupError) when `path` is not lexically under `root` or has a `.`/`..` component, when `root` or any
    folder between it and the file is a symlink or not a folder, when contained() resolves it outside `root`, and
    when the file exists in any form (O_CREAT|O_EXCL; O_NOFOLLOW also refuses a symlink). Missing folders are made
    one at a time after their parent is checked. The checkout is the reviewed head, so any of its folders can be a
    tracked symlink pointing anywhere: this is what keeps the unsandboxed setup from writing through one."""
    root, path = Path(root), Path(path)
    try:
        rel = path.relative_to(root)
    except ValueError:
        raise SetupError(f"{path} is not under {root}") from None
    if not rel.parts or any(part in (".", "..") for part in rel.parts):
        raise SetupError(f"{path} is not a plain path under {root}")
    if root.is_symlink() or not root.is_dir():
        raise SetupError(f"{root} is a symlink or not a folder; refusing to write under it")
    cur = root
    for part in rel.parts[:-1]:
        cur = cur / part
        if cur.is_symlink():
            raise SetupError(f"{cur} is a symlink; refusing to write through it")
        if not cur.exists():
            cur.mkdir()
        elif not cur.is_dir():
            raise SetupError(f"{cur} is not a folder")
    contained(path, root)
    try:
        fd = os.open(path, _NEW_FILE, 0o644)
    except OSError as e:            # EEXIST for any existing name, ELOOP for a symlink
        raise SetupError(f"{path} already exists or is a symlink; refusing to overwrite it ({e.strerror})") from e
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(fd, view):]
    finally:
        os.close(fd)
    return path


# ---- YAML through Ruby ----------------------------------------------------------------------------------------

def _ruby(script: str, stdin: str) -> str:
    p = subprocess.run([RUBY, "-ryaml", "-rjson", "-e", script], input=stdin, capture_output=True, text=True)
    if p.returncode != 0:
        raise SetupError(f"ruby YAML step failed: {p.stderr.strip()}")
    return p.stdout


def yaml_load(text: str) -> dict:
    out = json.loads(_ruby("STDOUT.write(JSON.generate(YAML.safe_load(STDIN.read)))", text))
    if not isinstance(out, dict):
        raise SetupError("frontmatter is not a mapping")
    return out


def yaml_dump(doc: dict) -> str:
    # line_width -1: no folding of long scalars, so the description stays on one line.
    text = _ruby("STDOUT.write(YAML.dump(JSON.parse(STDIN.read), line_width: -1))", json.dumps(doc))
    return text[4:] if text.startswith("---\n") else text


def split_frontmatter(text: str) -> tuple[str, str]:
    """(frontmatter, body) of a Markdown agent file delimited by `---` lines."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\n") != "---":
        raise SetupError("agent file does not start with a --- line")
    for i in range(1, len(lines)):
        if lines[i].rstrip("\n") == "---":
            return "".join(lines[1:i]), "".join(lines[i + 1:])
    raise SetupError("agent file frontmatter has no closing --- line")


# ---- tools ----------------------------------------------------------------------------------------------------

def split_tools(tools: str) -> list[str]:
    """The entries of a tools scalar (`Read, Bash, Agent(a, b), mcp__x`): split on commas outside parentheses."""
    out, cur, depth = [], [], 0
    for ch in tools:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth = max(0, depth - 1)
        if ch == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip())
    return [t for t in out if t]


def agent_deps(tools) -> list[str]:
    """Agent names inside `Agent(a, b)` entries of a tools value (a comma scalar or a list)."""
    entries = split_tools(tools) if isinstance(tools, str) else [str(t) for t in tools or []]
    out: list[str] = []
    for e in entries:
        if e.startswith("Agent(") and e.endswith(")"):
            out += [n.strip() for n in e[len("Agent("):-1].split(",") if n.strip()]
    return out


def restrict_agent_tools(tools):
    """Spec "Verdict only": the tools value with every Agent(...) entry replaced by Agent(test-runner) when the
    source named test-runner, and dropped otherwise. A bare `Agent` (any agent) counts as naming every agent and is
    replaced the same way. Returns (new tools value in the source's form, the agent names removed)."""
    as_list = not isinstance(tools, str)
    entries = [str(t) for t in tools or []] if as_list else split_tools(tools)
    kept, removed, runner = [], [], False
    for e in entries:
        if e == "Agent":
            removed.append("Agent (any)")
            runner = True
        elif e.startswith("Agent(") and e.endswith(")"):
            for n in (n.strip() for n in e[len("Agent("):-1].split(",")):
                if n == TEST_RUNNER:
                    runner = True
                elif n:
                    removed.append(n)
        else:
            kept.append(e)
    if runner:
        kept.append(f"Agent({TEST_RUNNER})")
    return (kept if as_list else ", ".join(kept)), removed


# ---- agent build ----------------------------------------------------------------------------------------------

@dataclass
class AgentBuild:
    agent_file: Path
    frontmatter: dict
    copied: list[Path] = field(default_factory=list)       # every file installed besides the agent file
    sources: list[tuple[Path, Path]] = field(default_factory=list)  # (source, destination) per copied file
    skills: list[str] = field(default_factory=list)
    dep_agents: list[str] = field(default_factory=list)
    removed_agents: list[str] = field(default_factory=list)  # Agent(...) names the verdict-only rule took out
    preexisting_claude: bool = False


def _copy_file(src: Path, dst: Path, build: AgentBuild, clone: Path) -> None:
    if "agent-memory" in src.parts or "agent-memory" in dst.parts:
        raise SetupError(f"refused to copy agent memory: {src}")
    if os.path.lexists(dst):
        # Only a tracked file of the checkout can be here (the setup writes each file once): never overwrite it.
        raise SetupError(f"{dst} already exists in the clone; refusing to overwrite it")
    # The source is read through symlinks (the run gets the content, not a link back to the team); the destination
    # is written by safe_write, never through one.
    safe_write(dst, Path(src).read_bytes(), clone)
    build.copied.append(dst)
    build.sources.append((src, dst))


def _files_under(d: Path) -> list[Path]:
    out = []
    for dirpath, dirnames, filenames in os.walk(d):
        dirnames[:] = sorted(n for n in dirnames if n != "agent-memory")
        out += [Path(dirpath) / f for f in sorted(filenames)]
    return out


def build_agent(clone: Path, model_field: str, effort_field: str | None,
                agent_src: Path | None = None, team_claude: Path = TEAM_CLAUDE) -> AgentBuild:
    """Install the setup's agent into <clone>/.claude/, file by file.

    The agent file is the team's change-reviewer (or `agent_src`) with `model:` and `effort:` replaced from the
    model line (effort removed when None) and `tools` restricted by restrict_agent_tools (verdict only). Also
    copied: every rules/ file, every file of each skill the frontmatter names, and the agent file of each agent the
    restricted tools may spawn (test-runner at most), unchanged. Agent memory is never copied. Every file is written
    by safe_write under the clone: refused when <clone>/.claude, or any folder on the way to the file, is a symlink.
    """
    agent_src = Path(agent_src) if agent_src else team_claude / "agents" / f"{AGENT_NAME}.md"
    clone = Path(clone)
    dot = clone / ".claude"
    if clone.is_symlink() or dot.is_symlink():
        link = dot if dot.is_symlink() else clone
        raise SetupError(f"{link} is a symlink; refusing to install the agent through it")
    build = AgentBuild(agent_file=dot / "agents" / f"{AGENT_NAME}.md", frontmatter={},
                       preexisting_claude=os.path.lexists(dot))
    fm_text, body = split_frontmatter(agent_src.read_text())
    fm = yaml_load(fm_text)
    if fm.get("name") != AGENT_NAME:
        raise SetupError(f"agent file name is {fm.get('name')!r}, expected {AGENT_NAME}")
    fm["model"] = model_field
    if effort_field is None:
        fm.pop("effort", None)
    else:
        fm["effort"] = effort_field
    if "tools" in fm:
        fm["tools"], build.removed_agents = restrict_agent_tools(fm["tools"])
    built = "---\n" + yaml_dump(fm) + "---\n" + body
    # Re-parse the built file: it must carry exactly the source frontmatter with model, effort and tools replaced.
    check = yaml_load(split_frontmatter(built)[0])
    if check != fm:
        raise SetupError("built agent frontmatter does not round-trip")
    if [d for d in agent_deps(check.get("tools", "")) if d != TEST_RUNNER]:
        raise SetupError("built agent tools still name an agent other than test-runner")
    build.frontmatter = fm
    if os.path.lexists(build.agent_file):
        raise SetupError(f"{build.agent_file} already exists in the clone; refusing to overwrite it")
    safe_write(build.agent_file, built.encode(), clone)

    for src in _files_under(team_claude / "rules"):
        _copy_file(src, dot / "rules" / src.relative_to(team_claude / "rules"), build, clone)
    skills = fm.get("skills") or []
    if not isinstance(skills, list):
        raise SetupError("frontmatter skills is not a list")
    for name in skills:
        sdir = team_claude / "skills" / name
        if not (sdir / "SKILL.md").is_file():
            raise SetupError(f"skill {name} named by the agent has no SKILL.md at {sdir}")
        for src in _files_under(sdir):
            _copy_file(src, dot / "skills" / name / src.relative_to(sdir), build, clone)
        build.skills.append(name)
    for dep in agent_deps(fm.get("tools", "")):
        src = team_claude / "agents" / f"{dep}.md"
        if not src.exists():
            raise SetupError(f"agent {dep} named in tools has no file at {src}")
        _copy_file(src, dot / "agents" / f"{dep}.md", build, clone)
        build.dep_agents.append(dep)
    return build


def disallowed_tools(clone: Path) -> list[str]:
    """--disallowedTools entries: the Workflow tool (it starts agents too) and Agent(<name>) for every built-in
    agent type and every agent file in <clone>/.claude/agents other than change-reviewer and test-runner."""
    names = list(BUILTIN_AGENTS)
    agents = clone / ".claude" / "agents"
    if agents.is_dir():
        names += sorted(p.stem for p in agents.glob("*.md") if p.stem not in (AGENT_NAME, TEST_RUNNER))
    return ["Workflow", *(f"Agent({n})" for n in names)]


# ---- SHA scan -------------------------------------------------------------------------------------------------

# A run of 7 or more hex digits standing alone (not inside a longer word): the shortest form git prints a commit
# in. Scanning prose and file bytes for tokens, not parsing a structured file.
_HEX = re.compile(r"(?<![0-9A-Za-z])[0-9A-Fa-f]{7,40}(?![0-9A-Za-z])")


def forbidden_hits(text: str, forbidden: list[str]) -> list[tuple[str, str]]:
    """(token, sha) for each hex token of 7 to 40 digits in text that is a prefix of a forbidden SHA."""
    hits = []
    for tok in sorted({m.lower() for m in _HEX.findall(text)}):
        for sha in forbidden:
            if sha.lower().startswith(tok):
                hits.append((tok, sha))
    return hits


def scan_for_shas(run_root: Path, clone: Path, forbidden: list[str], skip=()) -> list[tuple[str, str, str]]:
    """(file, token, sha) for each forbidden SHA prefix (7+ hex) in any run-root file outside the clone's checkout
    and the `skip` folders, plus everything under <clone>/.claude (the installed agent, rules, skills). The rest of
    the clone is not scanned: the setup puts no build output there (rr/cargohome.py), so it is the reviewed head's
    checkout and its .git, which the leak check covers, and any referenced file copied into it, which
    copy_referenced checked for forbidden SHAs. The one exception is a --warm run (rr/warm.py): its clone also holds
    the warm template's build output, made by the head's own tests in a make_clone of the head, so no later commit
    is in it. run.py skips the run's CARGO_HOME: third-party sources, .crate archives and git databases, whose own checks are
    in run.py step 5 (each git database holds no forbidden SHA, and no file under git/ was modified at or after the
    review start)."""
    hits = []
    files = []
    skipped = {Path(s) for s in skip}
    for dirpath, dirnames, filenames in os.walk(run_root):
        d = Path(dirpath)
        dirnames[:] = [n for n in dirnames if d / n not in skipped]
        if d == clone:
            dirnames[:] = [n for n in dirnames if n == ".claude"]
            continue
        files += [d / f for f in filenames]
    for f in files:
        try:
            text = f.read_bytes().decode("utf-8", "replace")
        except OSError:
            continue
        hits += [(str(f), tok, sha) for tok, sha in forbidden_hits(text, forbidden)]
    return hits


# ---- paths in the brief and order -----------------------------------------------------------------------------

# An absolute path in prose: a / followed by non-space characters that are not quoting or bracketing. The brief is
# free text, not a structured file, so a pattern is the right tool here.
_ABS_PATH = re.compile(r"(?<![\w.])/(?:Users|private|tmp|opt|var)/[^\s`'\"()<>,;]+")


def paths_in(text: str) -> list[str]:
    out = []
    for m in _ABS_PATH.findall(text):
        p = m.rstrip(".:")
        if p not in out:
            out.append(p)
    return out


@dataclass
class Referenced:
    copied: list[tuple[str, str]] = field(default_factory=list)     # (original, run-root path)
    dangling: list[tuple[str, str]] = field(default_factory=list)   # (run-root path, why it was not copied)
    outside: list[str] = field(default_factory=list)                # absolute paths left outside the run root


def _iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def copy_referenced(text: str, run_root: Path, mapping: dict[str, str], review_start: str,
                    forbidden: list[str]) -> Referenced:
    """For each absolute path in the (rewritten) text that maps under the run root and does not exist there, copy
    the original file in when it exists, is a regular file (not a link, not a folder), was last modified before
    the review started, and holds no forbidden SHA prefix. Anything else is listed as dangling with the reason.
    Paths outside the run root are listed apart (the run would look for them on the live machine, where the
    sandbox denies the answer-bearing trees). Single files only, each written by safe_write: nothing is copied over
    an existing path or through a symlink."""
    out = Referenced()
    back = {v: k for k, v in mapping.items()}
    start = _iso(review_start).timestamp()
    prefix = str(run_root) + "/"
    for p in paths_in(text):
        if not (p.startswith(prefix) or p == str(run_root)):
            out.outside.append(p)
            continue
        if os.path.lexists(p):
            continue
        orig = rewrite_paths(p, back)
        try:
            st = os.lstat(orig)
        except OSError:
            out.dangling.append((p, "no original file"))
            continue
        if not stat.S_ISREG(st.st_mode):
            out.dangling.append((p, "original is not a regular file"))
            continue
        if st.st_mtime >= start:
            out.dangling.append((p, f"original modified after the review started ({review_start})"))
            continue
        try:
            body = Path(orig).read_bytes()
        except OSError as e:
            out.dangling.append((p, f"original unreadable: {e}"))
            continue
        hits = forbidden_hits(body.decode("utf-8", "replace"), forbidden)
        if hits:
            out.dangling.append((p, f"original holds a forbidden SHA prefix ({hits[0][0]})"))
            continue
        dst = contained(p, run_root)
        safe_write(p, body, run_root)
        out.copied.append((orig, str(dst)))
    return out


# ---- the would-be command -------------------------------------------------------------------------------------

def run_prompt(brief: str) -> str:
    """The run's prompt: the brief verbatim, a blank line, then VERDICT_ONLY_LINE."""
    return brief + "\n\n" + VERDICT_ONLY_LINE


def run_env(zone: str, model_env: dict, run_root: Path, run_tmp: Path, home: Path = SB.HOME) -> dict:
    """The run's whole environment, without the auth token (auth_env adds it at a live launch):
    - KEEP_ENV from this process, PATH without the folders the profile does not let the run read;
    - HOME, CARGO_HOME and Claude Code's state (CLAUDE_CONFIG_DIR) in the run root (RUN_HOME_DIR, CARGO_HOME_DIR,
      CONFIG_DIR), RUSTUP_HOME the real ~/.rustup (read only under the profile), CARGO_NET_OFFLINE=true (the
      profile refuses crates.io anyway: cargo then fails at once instead of retrying), the temp folders on the
      run's own (TMPDIR and CLAUDE_CODE_TMPDIR);
    - ANTHROPIC_BASE_URL as claude-home sets it (MiniLLM);
    - the zone variables a team session gets, and the model line's env."""
    run_root = Path(run_root)
    env = {k: os.environ[k] for k in KEEP_ENV if k in os.environ}
    if "PATH" in env:
        keep: list[str] = []
        for d in env["PATH"].split(":"):
            if d and d not in keep and SB.read_allowed(d, home):
                keep.append(d)
        env["PATH"] = ":".join(keep)
    env["HOME"] = str(run_root / RUN_HOME_DIR)
    env["CARGO_HOME"] = str(run_root / CARGO_HOME_DIR)
    env["RUSTUP_HOME"] = str(Path(home) / ".rustup")
    env["CARGO_NET_OFFLINE"] = "true"
    env["TMPDIR"] = str(run_tmp) + "/"
    env["CLAUDE_CODE_TMPDIR"] = str(run_tmp)
    env["CLAUDE_CONFIG_DIR"] = str(run_root / CONFIG_DIR)
    env["ANTHROPIC_BASE_URL"] = SB.MINILLM_URL
    env.update(MAKEFILES=ZONE_MK, CODETEAM_HOME=CODETEAM_HOME, CODETEAM_ZONE=zone)
    env.update(model_env)
    allowed = {"MAKEFILES", "CODETEAM_HOME", "CODETEAM_ZONE", "CLAUDE_CODE_TMPDIR", *model_env}
    for k in env:
        if k.startswith(("CODETEAM_", "CLAUDE_CODE_")) or k == "MAKEFILES":
            if k not in allowed:
                raise SetupError(f"run environment carries {k}")
        if k.startswith("ANTHROPIC_") and k != "ANTHROPIC_BASE_URL":
            raise SetupError(f"run environment carries {k} before the launch")
    return env


def auth_env(access_file: Path = ACCESS_FILE) -> dict:
    """{"ANTHROPIC_AUTH_TOKEN": <client_key of claude-home's access.json>}, read by the parent for a live launch
    only. The value is never printed, written to a report, or put in command.json (those carry run_env's output,
    which has no token)."""
    try:
        key = json.loads(Path(access_file).read_text())["client_key"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SetupError(f"no client_key in {access_file}: {type(e).__name__}") from None
    if not isinstance(key, str) or not key:
        raise SetupError(f"no client_key in {access_file}")
    return {"ANTHROPIC_AUTH_TOKEN": key}


def claude_binary(link: Path = CLAUDE_LINK, home: Path = SB.HOME) -> Path:
    """The executable `link` resolves to, refused unless it is a file the profile lets the run read (on this machine
    ~/.local/share/claude/versions/<version>)."""
    target = Path(os.path.realpath(link))
    if not target.is_file():
        raise SetupError(f"{link} resolves to {target}, not a file")
    if not SB.read_allowed(target, home):
        raise SetupError(f"{link} resolves to {target}, which the sandbox profile does not let the run read")
    return target


def redact(env: dict) -> dict:
    return {k: ("<redacted>" if any(s in k.upper() for s in ("TOKEN", "KEY", "SECRET", "PASSWORD")) else v)
            for k, v in env.items()}


def run_argv(claude: Path, prompt: str, mcp_config: Path, disallowed: list[str]) -> list[str]:
    """claude headless, the change-reviewer as the main agent, stream-json transcript, no MCP server but the
    empty config (no live moot estate: spec Rules), no session persisted, no permission prompts, only the clone's
    project and local settings (the lane's user settings, hooks and plugins stay out), and the agent-spawning tools
    other than Agent(test-runner) denied. claude-home would add `--settings ~/.config/cliproxy-home/
    claude-settings.json`; that file holds only an `env` block (ANTHROPIC_BASE_URL, the token, an empty
    ANTHROPIC_API_KEY), which the run's environment carries instead (run_env, auth_env), so no --settings is passed.
    The run has no ANTHROPIC_API_KEY at all, where claude-home removes it from the environment and its settings set
    it empty. The caller wraps it in sandbox-exec (rr/sandbox.py)."""
    return [
        str(claude), "-p", prompt,
        "--agent", AGENT_NAME,
        "--output-format", "stream-json", "--verbose",
        "--mcp-config", str(mcp_config), "--strict-mcp-config",
        "--no-session-persistence",
        "--permission-mode", "bypassPermissions",
        "--setting-sources", "project,local",
        "--disallowedTools", ",".join(disallowed),
    ]
