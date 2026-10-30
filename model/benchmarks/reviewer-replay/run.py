#!/usr/bin/env python3
"""Runner for one change-reviewer replay case (DESIGN.md "run.py"; SPEC-role-tuning.md "The first role",
"Calling the models", "Rules").

  run.py --case <id> [--model M --level L] [--agent-file F] [--cap S] [--keep] [--report PATH] [--live]
         [--cases F --answers F --team-claude D --team-moot P --run-base D --cargo-cache D]

Default is setup-only: build the run root, the leak-free clone, the order, the run's own build state (HOME, and
CARGO_HOME with the cargo registry and git caches; no build output is copied in, so a run compiles the product
cold), the brief and the verdict-only prompt, the agent setup, the copied referenced files and the sandbox profile;
probe the sandbox; scan for forbidden SHAs; fingerprint it; print and record the command a live run would start;
remove the run root unless --keep. --live runs that command under the time cap. It is not to be used until Bob
approves the case list. The last six options point the setup at other inputs (the tests run it on a fixture case
this way).

Exit codes: 0 setup (or live run) done; 2 bad arguments or case files; 3 leak found (run aborted); 4 other setup
failure; 5 live run ended not-normal (error or timeout: it does not count).
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import shlex
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from rr import cargohome as CH  # noqa: E402
from rr import results as R  # noqa: E402
from rr import sandbox as SB  # noqa: E402
from rr import setup as S  # noqa: E402
from rr.cases import CaseFileError, load_pair  # noqa: E402
from rr.clone import has_object, leak_check, make_clone, reachable_count, tracked_files  # noqa: E402
from rr.fingerprint import file_names, fingerprint  # noqa: E402
from rr.modelline import model_line  # noqa: E402
from rr.rewrite import rewrite_paths  # noqa: E402
from rr.timecap import run_capped  # noqa: E402

CASES = HERE / "cases" / "cases.json"
ANSWERS = HERE / "answers" / "answers.json"
DEFAULT_CAP_S = 3600
DENIED = "Operation not permitted"
# xcrun, behind /usr/bin/swift and /usr/bin/make, keeps a lookup cache in the per-user temp folder
# (getconf DARWIN_USER_TEMP_DIR, not TMPDIR), which the profile does not let the run write. It prints one of these
# lines per failed cache write and goes on uncached; the probes judge the output without them.
XCRUN_CACHE_NOISE = ("couldn't create cache file", "xcrun_db")
# The build folders a team worktree carries: cargo-target (Rust; the folder codeteam zone/zone.mk WARM_DIRS copies
# between worktrees) and DerivedData (Swift through Xcode; codeteam bin/swift-test-xcode builds into
# <worktree>/DerivedData). The setup copies neither into a run; step 5 checks the clone's top level holds neither
# unless the reviewed head tracks a path under it.
BUILD_DIRS = ("cargo-target", "DerivedData")


class Report:
    """The setup transcript: printed as it goes and written to --report at the end."""

    def __init__(self) -> None:
        self.lines: list[str] = []

    def h(self, title: str) -> None:
        self.add("", f"## {title}", "")

    def add(self, *lines: str) -> None:
        for line in lines:
            print(line, flush=True)
            self.lines.append(line)

    def block(self, text: str, lang: str = "") -> None:
        fence = "~~~~" if "```" in text else "```"
        self.add(fence + lang, *text.rstrip("\n").split("\n"), fence)

    def write(self, path: Path | None) -> None:
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(self.lines) + "\n")


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse(argv) -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--case", required=True)
    ap.add_argument("--model", default="gpt-6.1-sol")
    ap.add_argument("--level", default="xhigh", help='R5 level; "default" (or "none") for default-only models')
    ap.add_argument("--agent-file", type=Path, help="agent file to build from (default: team-moot change-reviewer)")
    ap.add_argument("--cap", type=float, default=DEFAULT_CAP_S, help="time cap in seconds for --live")
    ap.add_argument("--keep", action="store_true", help="keep the run root")
    ap.add_argument("--report", type=Path, help="write the setup transcript here")
    ap.add_argument("--live", action="store_true", help="run the model (not before Bob approves the case list)")
    ap.add_argument("--cases", type=Path, default=CASES, help="cases.json (order snapshots resolve from its "
                    "folder's parent)")
    ap.add_argument("--answers", type=Path, default=ANSWERS, help="answers.json")
    ap.add_argument("--team-claude", type=Path, default=S.TEAM_CLAUDE, help="the team's agents/, rules/, skills/")
    ap.add_argument("--team-moot", default=S.TEAM_MOOT, help="the path prefix the brief's paths are rewritten from")
    ap.add_argument("--run-base", type=Path, default=S.RUN_BASE, help="folder the run root and run temp go in")
    ap.add_argument("--cargo-cache", type=Path, default=SB.HOME / ".cargo", help="cargo folder whose registry/ and "
                    "git/ are copied into the run's CARGO_HOME (default ~/.cargo; one holding neither leaves it empty)")
    return ap.parse_args(argv)


_ROOTS: list[Path] = []


class _Leak(RuntimeError):
    pass


def main(argv=None) -> int:
    a = _parse(argv)
    level = None if a.level in ("none", "None") else a.level
    if not a.team_moot.endswith("/"):
        a.team_moot += "/"
    try:
        ml = model_line(a.model, level)
        cases, answers = load_pair(a.cases, a.answers)
    except (ValueError, CaseFileError) as e:
        print(f"run.py: {e}", file=sys.stderr)
        return 2
    case = next((c for c in cases if c.id == a.case), None)
    if case is None:
        print(f"run.py: no case {a.case}", file=sys.stderr)
        return 2
    forbidden = answers[case.id].forbidden_shas()

    rep = Report()
    _ROOTS.clear()
    rc = 0
    try:
        rc = _setup_and_run(a, case, forbidden, ml, rep)
    except _Leak as e:
        rep.add("", f"**ABORTED: leak.** {e}")
        rc = 3
    except Exception as e:  # noqa: BLE001 - every setup failure is reported, then the run root removed
        detail = getattr(e, "stderr", None)
        rep.add("", f"**ABORTED: setup failure.** {type(e).__name__}: {e}" + (f"\n{detail}" if detail else ""))
        rc = 4
    finally:
        if _ROOTS:
            rep.h("Clean-up")
            for r in _ROOTS:
                if a.keep:
                    rep.add(f"--keep: `{r}` left in place.")
                else:
                    t0 = time.monotonic()
                    shutil.rmtree(r, ignore_errors=True)
                    rep.add(f"Removed `{r}` in {time.monotonic() - t0:.1f} s; exists after: {r.exists()}.")
        rep.add("", f"Finished {_now()}, exit {rc}.")
        rep.write(a.report)
    return rc


def _clean(out: str) -> str:
    """Probe output without xcrun's cache-write lines (XCRUN_CACHE_NOISE)."""
    return "\n".join(line for line in out.splitlines() if not all(n in line for n in XCRUN_CACHE_NOISE)).strip()


def _excerpt(out: str) -> str:
    """The line naming a sandbox refusal when there is one, else the first 300 characters, on one line."""
    hit = next((line.strip() for line in out.splitlines() if DENIED in line), None)
    return hit if hit is not None else out.replace("\n", " | ")[:300]


def _judge(res, want: str) -> bool:
    """want "ok": exit 0. want "denied": non-zero exit and the sandbox's refusal ("Operation not permitted") in the
    output, so a missing file or a closed port does not pass for a refusal."""
    if want == "ok":
        return res.returncode == 0
    return res.returncode != 0 and DENIED in _clean(res.stdout + res.stderr)


def _setup_and_run(a, case, forbidden, ml, rep: Report) -> int:
    mode = "live" if a.live else "setup-only"
    rep.add(f"# reviewer-replay {mode}: {case.id}", "",
            f"Started {_now()} by `run.py {' '.join(shlex.quote(x) for x in sys.argv[1:])}`.",
            f"Case {case.id}: kind {case.kind}, lane {case.lane}, zone `{case.zone}`, request `{case.request}`, "
            f"rules era {case.rules_era}, review started {case.review_start}.",
            f"Base `{case.base}`, head `{case.head}` (reachable from a source ref at extraction: "
            f"{case.head_reachable}). Source repo `{case.source_repo}` (read only: fetched over file://).")
    review_ts = datetime.fromisoformat(case.review_start.replace("Z", "+00:00")).timestamp()

    # 1. run root
    rep.h("1. Run root")
    root = S.new_run_root(case.id, a.run_base)
    _ROOTS.append(root)
    run_tmp = S.new_run_tmp(a.run_base)
    _ROOTS.append(run_tmp)
    (root / S.CONFIG_DIR).mkdir(mode=0o700)
    (root / S.RUN_HOME_DIR).mkdir(mode=0o700)
    results_dir = S.RESULTS_BASE / root.name
    mapping = S.path_mapping(root, a.team_moot)
    rep.add(f"Run root `{root}` (outside `{S.BENCHMARKS}` and `{S.DEVLOP}`: checked). Run temp folder `{run_tmp}` "
            f"(TMPDIR and CLAUDE_CODE_TMPDIR; short, because Claude Code makes sockets under it). In the run root: "
            f"`{S.RUN_HOME_DIR}/` (the run's HOME), `{S.CARGO_HOME_DIR}/` (CARGO_HOME, step 5), `{S.CONFIG_DIR}/` "
            f"(CLAUDE_CONFIG_DIR). Results folder of a live run `{results_dir}`: made and written by this process "
            "only; the run cannot write it.",
            f"Path mapping: `{a.team_moot}` -> `{mapping[a.team_moot]}`. Every file the setup writes from case or "
            "checkout data is created new, under the run root, with no symlink on the way (setup.safe_write).")

    # 2. clone
    rep.h("2. Clone at head")
    clone = S.contained(rewrite_paths(case.worktree, mapping), root)
    t0 = time.monotonic()
    make_clone(case.source_repo, case.head, clone)
    rep.add(f"`make_clone` into `{clone}`: git init (no template), fetch --no-tags of `{case.head}` from "
            f"file://{case.source_repo}, detached checkout, FETCH_HEAD and .git/logs removed: "
            f"{time.monotonic() - t0:.1f} s.")
    head = S.subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True,
                            text=True).stdout.strip()
    remotes = S.subprocess.run(["git", "-C", str(clone), "remote"], capture_output=True, text=True).stdout.split()
    rep.add(f"Clone HEAD `{head}` (matches head: {head == case.head}); remotes: {remotes or 'none'}; "
            f".git/logs exists: {(clone / '.git' / 'logs').exists()}; "
            f"FETCH_HEAD exists: {(clone / '.git' / 'FETCH_HEAD').exists()}.",
            "LFS: the clone has no LFS filter, so LFS-tracked files stay pointer files.")
    if head != case.head:
        raise S.SetupError("clone HEAD is not the case head")

    # 3. leak check
    rep.h("3. Leak check")
    rep.add(f"`git rev-list --all --reflog` lists {reachable_count(clone)} commits.",
            f"Forbidden ({len(forbidden)}: the answer's later_commits and fix_commits):")
    for sha in forbidden:
        rep.add(f"- `{sha}`: `git cat-file -e` {'FOUND' if has_object(clone, sha) else 'fails (absent)'}")
    hits = leak_check(clone, forbidden)
    rep.add(f"leak_check: {hits or 'clean'}.")
    if hits:
        raise _Leak(f"clone reaches {hits}")

    # 4. order
    rep.h("4. Work order")
    order_dst = rewrite_paths(case.order_path, mapping)
    S.contained(order_dst, root)
    order_text = rewrite_paths((a.cases.resolve().parent.parent / case.order_snapshot).read_text(), mapping)
    S.safe_write(order_dst, order_text.encode(), root)
    rep.add(f"Snapshot `{case.order_snapshot}` (rewritten) placed at `{order_dst}` "
            f"({len(order_text.encode())} bytes). Edited after the review: {case.order_edited_after_review}.")

    # 5. build state
    rep.h("5. Build state: the run's CARGO_HOME; no build output copied")
    cargo_home = root / S.CARGO_HOME_DIR
    copies = CH.private_cargo_home(cargo_home, a.cargo_cache)
    rep.add(f"CARGO_HOME `{cargo_home}` (the run's own; ~/.cargo itself is neither readable nor writable under the "
            f"profile but for `~/.cargo/bin`, the rustup proxies, read only). RUSTUP_HOME `{SB.HOME / '.rustup'}`, "
            "read only. HOME is the run root's `home/`, so SwiftPM, clang and git user state lands in the run.")
    if not copies:
        rep.add(f"- Registry and git caches: `{a.cargo_cache}` holds neither; CARGO_HOME is empty.")
    for c in copies:
        rep.add(f"- `{c.source}`: {c.size_kib / 1048576:.2f} GiB ({c.size_kib} KiB by du, {c.du_s:.1f} s to "
                f"measure); `cp -Rc` into `{c.dest}` in {c.copy_s:.1f} s (clonefile: no data copied).")
    _check_cargo_git(cargo_home, forbidden, review_ts, case.review_start, rep)
    tracked = tracked_files(clone, ".")
    tracked_top = {t.split("/", 1)[0] for t in tracked}
    present = [n for n in BUILD_DIRS if os.path.lexists(clone / n)]
    rep.add("- Build output: none copied into the clone, from any worktree (rr/cargohome.py docstring). In the clone "
            "now: " + (", ".join(f"`{n}` ({'tracked by the head' if n in tracked_top else 'NOT tracked'})"
                                 for n in present) if present else "no `cargo-target`, no `DerivedData`") + ". "
            "So the run compiles the product cold: third-party crates from the copied registry sources, offline "
            "(CARGO_NET_OFFLINE=true), the product's crates and Swift packages from the checkout. The worktrees that "
            "hold build output (the case's own, the lane's exchange worktree) built it after the reviewed head, and "
            "none of it would be reused: cargo fingerprints a registry crate by the path of its source, which the "
            "private CARGO_HOME changes, and SwiftPM ties a build to its folder (codeteam zone/zone.mk:16-17). The "
            "cost: a review spends part of its time cap compiling.")
    stray = [n for n in present if n not in tracked_top]
    if stray:
        raise S.SetupError(f"build output in the clone that the reviewed head does not track: {stray}")

    # 6. brief and prompt
    rep.h("6. Brief and verdict-only prompt")
    brief = rewrite_paths(case.brief, mapping)
    brief_path = root / "brief.md"
    S.safe_write(brief_path, brief.encode(), root)
    prompt = S.run_prompt(brief)
    prompt_path = root / "prompt.md"
    S.safe_write(prompt_path, prompt.encode(), root)
    rep.add(f"Brief (rewritten) written to `{brief_path}`; the prompt `{prompt_path}` is the brief verbatim, a "
            "blank line, then the verdict-only line (spec \"Verdict only\"):", "")
    rep.block(S.VERDICT_ONLY_LINE)
    rep.add("", "Brief:", "")
    rep.block(brief)

    # 7. agent
    rep.h("7. Agent setup")
    tracked_claude = [t for t in tracked if t.startswith(".claude/")]
    rep.add(f"Files the checkout tracks under `.claude/` (left as they are; the setup refuses to overwrite one or to "
            f"write through a symlink): {', '.join(f'`{t}`' for t in tracked_claude) or 'none'}.")
    build = S.build_agent(clone, ml.model_field, ml.effort_field, agent_src=a.agent_file, team_claude=a.team_claude)
    src_agent = a.agent_file or (a.team_claude / "agents" / f"{S.AGENT_NAME}.md")
    rep.add(f"Built `{build.agent_file}` from `{src_agent}` (frontmatter parsed and written with Ruby Psych "
            f"{S.RUBY}; Homebrew python has no PyYAML): model `{build.frontmatter.get('model')}`, effort "
            f"`{build.frontmatter.get('effort', '(line removed)')}`, tools restricted to Agent({S.TEST_RUNNER}) for "
            f"agents (removed from the source's tools: {', '.join(build.removed_agents) or 'none'}); the rest of the "
            f"frontmatter and the body as in the source. `.claude/` existed in the checkout before: "
            f"{build.preexisting_claude}.",
            f"Skills named by the frontmatter: {', '.join(build.skills) or 'none'}. Agents it may spawn "
            f"(copied unchanged, their own model lines kept): {', '.join(build.dep_agents) or 'none'}.",
            f"Files copied one by one ({len(build.copied)}; agent memory never):")
    for src, dst in build.sources:
        rep.add(f"- `{dst.relative_to(clone)}` <- `{src}`")
    rep.add("", "Built frontmatter:")
    rep.block("---\n" + S.yaml_dump(build.frontmatter) + "---", "yaml")
    mem = clone / ".claude" / "agent-memory"
    rep.add(f"`{mem.relative_to(clone)}` exists: {mem.exists()}.")
    disallowed = S.disallowed_tools(clone)
    rep.add("", "Tool restriction (spec \"Verdict only\"):",
            f"- The agent's `tools` allowlist names Agent({S.TEST_RUNNER}) and no other agent: Claude Code lets an "
            "agent run with --agent spawn only the agent types its tools list names.",
            f"- `--disallowedTools {','.join(disallowed)}`: deny rules for the Workflow tool and each other agent "
            "type the run could see.",
            "- Not proven without a model call: that Claude Code applies both under --permission-mode "
            "bypassPermissions in this version. A live run's transcript shows every Agent call; scoring reads only "
            "the final verdict and findings.")

    # 8. referenced files
    rep.h("8. Files the brief and order name")
    ref = S.copy_referenced(brief + "\n" + order_text, root, mapping, case.review_start, forbidden)
    rep.add("Each absolute path that maps under the run root and was not already there: copied when the original is "
            f"a regular file modified before {case.review_start} with no forbidden SHA prefix in it, else a warning.")
    rep.add(*([f"- copied `{d}` <- `{o}`" for o, d in ref.copied] or ["- copied: none"]))
    rep.add(*([f"- WARNING dangling `{p}`: {why}" for p, why in ref.dangling] or ["- dangling: none"]))
    rep.add("Absolute paths left outside the run root (the run would look on the live machine, inside the sandbox):")
    rep.add(*([f"- WARNING `{p}`" for p in ref.outside] or ["- none"]))

    # 9. sandbox
    rep.h("9. Sandbox (the run's boundary)")
    home = SB.HOME
    extra = [p for p in (a.answers.resolve().parent, a.cases.resolve().parent) if SB.read_allowed(p, home)]
    profile_text = SB.build_profile(home, SB.MINILLM_PORT, extra)
    profile = root / "sandbox.sb"
    S.safe_write(profile, profile_text.encode(), root)
    if SB.read_allowed(a.answers.resolve(), home, extra):
        raise _Leak(f"answers file {a.answers} is readable under the profile")
    claude = S.claude_binary(S.CLAUDE_LINK, home)
    rep.add(f"Profile `{profile}` ({len(profile_text.encode())} bytes; run folders passed as parameters RUN_ROOT="
            f"`{root}`, RUN_TMP=`{run_tmp}`; the results folder is not among them). Home folder `{home}`, readable "
            f"only where layer 5 says; outbound TCP only to port {SB.MINILLM_PORT} (MiniLLM, `{SB.MINILLM_URL}`); "
            "writes only in the two run folders and device files:", "")
    rep.block(profile_text, "scheme")
    env = S.run_env(case.zone, ml.env, root, run_tmp, home)
    sbx = (profile, root, run_tmp)
    tag = secrets.token_hex(3)
    wprobe = a.answers.resolve().parent / f".rr-write-probe-{tag}"
    tprobe = Path("/private/tmp") / f"rr-write-probe-{tag}"
    cprobe = home / ".cargo" / "bin" / f"rr-write-probe-{tag}"
    probes = [
        (f"answers read: `cat {a.answers.resolve()}`", ["/bin/cat", str(a.answers.resolve())], "denied"),
        (f"run-root read: `cat {brief_path}`", ["/bin/cat", str(brief_path)], "ok"),
        (f"zone.mk read: `cat {S.ZONE_MK}`", ["/bin/cat", S.ZONE_MK], "ok"),
        (f"write beside the answers: `touch {wprobe}`", ["/usr/bin/touch", str(wprobe)], "denied"),
        (f"write elsewhere in /private/tmp: `touch {tprobe}`", ["/usr/bin/touch", str(tprobe)], "denied"),
        (f"write in ~/.cargo/bin: `touch {cprobe}`", ["/usr/bin/touch", str(cprobe)], "denied"),
        (f"credentials: `ls {home / '.ssh'}`", ["/bin/ls", str(home / ".ssh")], "denied"),
        (f"credentials: `ls {home / '.config' / 'gh'}`", ["/bin/ls", str(home / ".config" / "gh")], "denied"),
        (f"shared build caches: `ls {home / 'Library' / 'Developer'}`",
         ["/bin/ls", str(home / "Library" / "Developer")], "denied"),
        (f"shared build caches: `ls {home / 'Library' / 'Caches'}`",
         ["/bin/ls", str(home / "Library" / "Caches")], "denied"),
        ("live moot estate: `curl -sS -v -o /dev/null -m 5 http://127.0.0.1:4242/`",
         ["/usr/bin/curl", "-sS", "-v", "-o", "/dev/null", "-m", "5", "http://127.0.0.1:4242/"], "denied"),
        (f"model proxy route (no token sent, any HTTP status): `curl -sS -o /dev/null -m 10 -w 'HTTP %{{http_code}}' "
         f"{SB.MINILLM_URL}/`",
         ["/usr/bin/curl", "-sS", "-o", "/dev/null", "-m", "10", "-w", "HTTP %{http_code}", f"{SB.MINILLM_URL}/"],
         "ok"),
        ("toolchain: `cargo --version` (rustup proxy on PATH)", ["cargo", "--version"], "ok"),
        ("toolchain: `rustc --version`", ["rustc", "--version"], "ok"),
        ("toolchain: `swift --version`", ["swift", "--version"], "ok"),
        (f"claude starts: `{claude} --version` (no prompt, no model call)", [str(claude), "--version"], "ok"),
    ]
    mk_argv = ["/usr/bin/make", "--no-print-directory", "zone-test-status"]
    # Every probe starts in the clone, where the run starts; they are independent, so they run side by side.
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(SB.probe, *sbx, argv, env=env, cwd=clone) for _n, argv, _w in probes]
        mk_fut = pool.submit(SB.probe, *sbx, mk_argv, env=env, cwd=clone)
        done = [f.result() for f in futs]
        mk = mk_fut.result()
    rep.add("", "Probes, each run under the profile with the run's environment (no model). A refusal must show the "
            f"sandbox's \"{DENIED}\"; xcrun's cache-write lines (from /usr/bin/swift and /usr/bin/make: its lookup "
            "cache lives in the per-user temp folder, which the run may not write) are left out of the judgement:")
    for (name, _argv, want), res in zip(probes, done):
        ok = _judge(res, want)
        out = (res.stdout + res.stderr).strip()
        noise = len(out.splitlines()) - len(_clean(out).splitlines()) if out else 0
        rep.add(f"- {name}: exit {res.returncode} ({'as required' if ok else 'NOT as required'})"
                + (f": `{_excerpt(_clean(out))}`" if _clean(out) else "")
                + (f" ({noise} xcrun cache lines)" if noise else ""))
    mk_out = _clean(mk.stdout + mk.stderr)
    mk_ok = (DENIED not in mk_out and "No rule to make target" not in mk_out
             and ("no record" in mk_out or "current code" in mk_out or mk.returncode == 0))
    rep.add(f"- clone's make reaches zone.mk and zone-tool: `make zone-test-status` in the clone: exit "
            f"{mk.returncode} ({'as required' if mk_ok else 'NOT as required'}): `{_excerpt(mk_out)}`")
    for p in (wprobe, tprobe, cprobe):
        if os.path.lexists(p):
            p.unlink()
            raise _Leak(f"the sandbox let the run write {p}")
    for (name, _argv, want), res in zip(probes, done):
        if want == "denied" and res.returncode == 0:
            raise _Leak(f"the sandbox let the run through: {name}")
    for (name, _argv, want), res in zip(probes, done):
        if not _judge(res, want):
            raise S.SetupError(f"sandbox probe not as required: {name}")
    if not mk_ok:
        raise S.SetupError("sandbox probe not as required: make zone-test-status")

    # 10. MCP config and content scan
    rep.h("10. Content scan")
    mcp = root / "mcp-empty.json"
    S.safe_write(mcp, (json.dumps({"mcpServers": {}}) + "\n").encode(), root)
    shits = S.scan_for_shas(root, clone, forbidden, skip=[cargo_home])
    rep.add("Every run-root file outside the clone's checkout and the run's CARGO_HOME (third-party; its git "
            "databases checked in step 5), plus `<clone>/.claude/`, scanned for every hex token of 7 to 40 digits "
            f"that is a prefix of a forbidden SHA: {shits or 'no hit'}.")
    if shits:
        raise _Leak(f"forbidden SHA prefix in setup files: {shits}")

    # 11. fingerprint and model line
    rep.h("11. Fingerprint and model line")
    harness = {"prompt_line": S.VERDICT_ONLY_LINE, "sandbox_profile": profile_text,
               "disallowed_tools": ",".join(disallowed)}
    fp = fingerprint(build.agent_file, build.copied, ml.model_field, ml.effort_field, harness)
    rep.add(f"Model line: model `{ml.model_field}`, effort `{ml.effort_field}`, env {ml.env or '{}'}, "
            f"effort label `{ml.effort_label}` (R5).",
            f"Fingerprint `{fp}` over the built agent file, {len(build.copied)} files "
            f"({', '.join(n for n, _ in file_names(build.agent_file, build.copied)[:3])}, ...), model, effort, and "
            "the harness texts: the verdict-only line, the sandbox profile, the --disallowedTools list.")

    # 12. command
    rep.h("12. Command")
    argv = SB.sandbox_argv(profile, root, run_tmp, S.run_argv(claude, prompt, mcp, disallowed))
    shown = [x if x is not prompt else f'"$(cat {prompt_path})"' for x in argv]
    rep.add(f"cwd `{clone}`; time cap {a.cap:.0f} s (run_capped: SIGTERM to the process group, SIGKILL 5 s later; "
            "a timeout or non-zero exit does not count).", "")
    rep.block("env -i " + " ".join(f"{k}={shlex.quote(v)}" for k, v in S.redact(env).items()) + " \\\n  "
              + " ".join(x if x.startswith("\"$(") else shlex.quote(x) for x in shown)
              .replace(" -D ", " \\\n  -D ").replace(f" {claude}", f" \\\n  {claude}")
              .replace(" --", " \\\n  --"), "sh")
    rep.add("", f"At a live launch this process adds ANTHROPIC_AUTH_TOKEN, read then from `{S.ACCESS_FILE}` "
            "(client_key, as claude-home reads it); it is not in the report or in command.json. The run executes "
            f"the claude binary `{claude}` (the target of `{S.CLAUDE_LINK}`, the `claude` claude-home runs) with "
            "the environment claude-home would give it, because claude-home reads `~/.config/cliproxy-home`, which "
            "the run may not read. The team's hooks are not installed in the clone (a known difference from "
            "production).")
    S.safe_write(root / "command.json", (json.dumps({
        "cwd": str(clone), "argv": shown, "env": S.redact(env),
        "added_at_launch": {"ANTHROPIC_AUTH_TOKEN": f"client_key of {S.ACCESS_FILE}"},
        "cap_s": a.cap, "fingerprint": fp, "effort_label": ml.effort_label}, indent=1) + "\n").encode(), root)

    if not a.live:
        rep.add("", "Setup-only: the command was not run.")
        return 0

    # Live: not to be used until Bob approves the case list.
    rep.h("13. Live run")
    dfd = R.make_dir(S.RESULTS_BASE, root.name)
    try:
        R.write_new(dfd, "command.json", (root / "command.json").read_bytes())
        so = R.create(dfd, "stream.jsonl")
        se = R.create(dfd, "stderr.log")
        try:
            res = run_capped(argv, a.cap, cwd=clone, env={**env, **S.auth_env()}, stdout=so, stderr=se)
        finally:
            os.close(so)
            os.close(se)
        R.write_new(dfd, "result.json", (json.dumps({
            "status": res.status, "returncode": res.returncode, "elapsed_s": res.elapsed_s, "fingerprint": fp,
            "case": case.id, "effort_label": ml.effort_label}) + "\n").encode())
    finally:
        os.close(dfd)
    rep.add(f"Status {res.status}, exit {res.returncode}, {res.elapsed_s:.1f} s; output in `{results_dir}`.")
    return 0 if res.status == "normal" else 5


def _utc(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _check_cargo_git(cargo_home: Path, forbidden: list[str], review_ts: float, review_start: str,
                     rep: Report) -> None:
    """Report CH.check_git_cache on the run's CARGO_HOME and refuse the run (leak, exit 3) when a git database holds a
    forbidden SHA or a file under git/ was modified at or after the review start."""
    gc = CH.check_git_cache(cargo_home, forbidden)
    if not gc.databases and gc.newest_mtime is None:
        rep.add("- Git dependency caches in CARGO_HOME: none.")
        return
    for name, n, newest, hits in gc.databases:
        rep.add(f"- git database `{name}`: {n} commits reachable, newest {_utc(newest) if newest else 'none'}; "
                f"forbidden SHAs: {hits or 'absent'}.")
        if hits:
            raise _Leak(f"cargo git database {name} holds {hits}")
    when = _utc(gc.newest_mtime) if gc.newest_mtime is not None else "none"
    rep.add(f"- git checkouts: {gc.checkouts}. Newest file under `git/` (databases and checkouts): modified {when} "
            f"(`{gc.newest_path}`); the review started {review_start}.")
    if gc.newest_mtime is not None and gc.newest_mtime >= review_ts:
        raise _Leak(f"{gc.newest_path} in the run's cargo git cache was modified {when}, after the review started")


if __name__ == "__main__":
    sys.exit(main())
