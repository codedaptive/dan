#!/usr/bin/env python3
"""Runner for one change-reviewer replay case (DESIGN.md "run.py"; SPEC-role-tuning.md "The first role",
"Calling the models", "Rules").

  run.py --case <id> [--model M --level L] [--agent-file F] [--cap S] [--keep] [--report PATH] [--live]
         [--stable-root] [--prerun-save DIR | --warm DIR]
         [--cases F --answers F --team-claude D --team-moot P --run-base D --cargo-cache D --swiftpm-cache D]

Default is setup-only: build the run root, the leak-free clone, the order, the run's own build state (HOME, with a
copy of the SwiftPM repository cache and a .gitconfig that points the cached package URLs at it, and CARGO_HOME with
the cargo registry and git caches; no build output is copied in, so a run compiles the product cold, unless --warm
restores a warm template), the brief and the verdict-only prompt, the agent setup, the copied referenced files, the
sandbox profile and the swift shim; probe the sandbox; scan for forbidden SHAs; fingerprint it; print and record the
command a live run would start; remove the run root unless --keep. --live runs that command under the time cap. It
is not to be used until Bob approves the case list. The last seven options point the setup at other inputs (the
tests run it on a fixture case this way).

Warm builds (rr/warm.py): --prerun-save DIR does the setup, then runs the zone's tests at head under the sandbox (no
model) and moves the clone and CARGO_HOME into DIR as the case's warm template. --warm DIR restores that template
(the clone with the build output of the head's own tests, and its CARGO_HOME) in place of a fresh clone and the
cargo cache copy. Both, and --stable-root, use the fixed run root <run base>/rr-<case>, where the template was
built. --prerun-save cannot go with --warm or --live.

Exit codes: 0 setup (or live run, or prerun) done; 2 bad arguments or case files; 3 leak found (run aborted); 4
other setup failure; 5 live run ended not-normal (error, timeout or pty-unchecked: not scored), or a prerun's log
could not be read (pty-unchecked); 6 live tool output or prerun output matched a pseudo-terminal open failure
(pty-refused: not scored, re-run).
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
from rr import gitsafe  # noqa: E402
from rr import ptyrefused  # noqa: E402
from rr import results as R  # noqa: E402
from rr import sandbox as SB  # noqa: E402
from rr import setup as S  # noqa: E402
from rr import swiftpmcache  # noqa: E402
from rr import swiftshim  # noqa: E402
from rr import warm  # noqa: E402
from rr.cases import CaseFileError, load_pair  # noqa: E402
from rr.clone import has_object, leak_check, make_clone, reachable_count, tracked_files  # noqa: E402
from rr.fingerprint import file_names, fingerprint, harness_texts  # noqa: E402
from rr.modelline import model_line  # noqa: E402
from rr.rewrite import rewrite_paths  # noqa: E402
from rr.timecap import run_capped  # noqa: E402

CASES = HERE / "cases" / "cases.json"
ANSWERS = HERE / "answers" / "answers.json"
DEFAULT_CAP_S = 3600
DENIED = "Operation not permitted"
# xcrun, behind /usr/bin/swift and /usr/bin/make, keeps a lookup cache in the per-user folder's T and C folders
# (getconf DARWIN_USER_TEMP_DIR and its sibling, not TMPDIR). The profile lets the run write there (rr/sandbox.py
# layer 7), so the
# probes should not print these lines; if xcrun does print one (a cache it cannot create for another reason) it goes
# on uncached, and the line says nothing about the sandbox, so the probes still judge the output without them.
XCRUN_CACHE_NOISE = ("couldn't create cache file", "xcrun_db")
# The build folders a team worktree carries: cargo-target (Rust; the folder codeteam zone/zone.mk WARM_DIRS copies
# between worktrees) and DerivedData (Swift through Xcode; codeteam bin/swift-test-xcode builds into
# <worktree>/DerivedData). The setup copies neither in from any worktree; step 5 refuses a clone whose top level holds
# one the reviewed head tracks nothing under, except on `--warm`, whose restored template holds the head's own build
# output (rr/warm.py).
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
    ap.add_argument("--swiftpm-cache", type=Path, default=SB.HOME / "Library/Caches/org.swift.swiftpm/repositories",
                    help="SwiftPM repositories folder whose third-party repos (all but moot-*) are copied into the "
                    "run's HOME (default ~/Library/Caches/org.swift.swiftpm/repositories; a missing one copies none)")
    ap.add_argument("--stable-root", action="store_true", help="run root <run base>/rr-<case> (one run per case at "
                    "a time), so a warm build made at that path is reused")
    ap.add_argument("--prerun-save", type=Path, help="no model: build and test the zone at head under the sandbox, "
                    "then move the clone and CARGO_HOME into this folder as the case's warm template")
    ap.add_argument("--warm", type=Path, help="start from the warm template in this folder (clone and CARGO_HOME, "
                    "copied with cp -Rpc into a staging folder in the run base, checked there, then renamed to the "
                    "same paths) instead of a fresh clone and a cold build")
    return ap.parse_args(argv)


_ROOTS: list[Path] = []


class _Leak(RuntimeError):
    pass


def main(argv=None) -> int:
    a = _parse(argv)
    # A prerun saves a template and calls no model; it neither starts from a template nor runs live.
    if a.prerun_save and (a.warm or a.live):
        print("run.py: --prerun-save cannot go with --warm or --live", file=sys.stderr)
        return 2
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
    stable = bool(a.stable_root or a.prerun_save or a.warm)
    # Appended to _ROOTS only once made: a stable root held by another run of the case raises FileExistsError here,
    # and clean-up must not remove that run's root.
    # root_id: the stable root's folder identity, taken by stable_root as it makes the folder; restore refuses a run
    # root that is no longer that folder. None for a fresh root, which --warm never uses (--warm implies stable).
    if stable:
        root, root_id = warm.stable_root(a.run_base, case.id)
    else:
        root, root_id = S.new_run_root(case.id, a.run_base), None
    _ROOTS.append(root)
    run_tmp = S.new_run_tmp(a.run_base)
    _ROOTS.append(run_tmp)
    (root / S.CONFIG_DIR).mkdir(mode=0o700)
    (root / S.RUN_HOME_DIR).mkdir(mode=0o700)
    # A results folder per run even when the run root is the stable one, so warm runs of a case do not collide.
    res_name = f"rr-{case.id}-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + secrets.token_hex(3)
    results_dir = S.RESULTS_BASE / res_name
    mapping = S.path_mapping(root, a.team_moot)
    if stable:
        rep.add(f"Stable run root (--stable-root, --prerun-save or --warm): `{root}` is the same path for every such "
                "run of the case, so build output made there stays valid when restored there; one run of the case "
                "holds it at a time.")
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
    if a.warm:
        # The template's clone was made by make_clone at this same path, then ran only the head's own tests besides
        # the setup's own writes (the referenced files, checked by copy_referenced at prerun time; .claude/ removed);
        # restore brings its CARGO_HOME back too (step 5 copies nothing).
        # survivor_writable: the per-user T/ and C/ (rr/sandbox.py layer 7). RUN_TMP is not passed: it lies below the
        # run base, so the base cannot be inside it. Restore refuses to stage inside any folder named.
        st = warm.restore(a.warm, clone, root / S.CARGO_HOME_DIR, case.id, case.head, run_root=root,
                          run_root_id=root_id,
                          survivor_writable=(f"{SB.per_user_dir()}/T", f"{SB.per_user_dir()}/C"))
        rep.add(f"`warm.restore` from the warm template `{a.warm}` (its status.json names case {st.get('case')} at "
                f"head {st.get('head')}; prerun {st.get('status')}, exit {st.get('returncode')}, swift_rc "
                f"{st.get('swift_rc')}, rust_rc {st.get('rust_rc')}): its clone and CARGO_HOME copied with `cp -Rpc` "
                "(copy-on-write, modes and mtimes kept) into a new staging folder (`.rr-restore-*`, mode 0700) in the "
                "run base, outside the run root a surviving prerun process could write; there, the .git check, "
                "`git checkout HEAD -- .` (rr/gitsafe.py: hooks, fsmonitor, attributesFile and filter drivers off), "
                "checks that neither the index nor any tracked file differs from HEAD and that HEAD is the case head; "
                f"then both renamed into place at `{clone}` and `{root / S.CARGO_HOME_DIR}` (relative to the run "
                "root opened with no symlink followed and checked to be the folder stable_root made; no symlink "
                f"followed below it): {time.monotonic() - t0:.1f} s. The template's clone was made by `make_clone` "
                "(git init, fetch of head alone, FETCH_HEAD and .git/logs removed) at this same path.")
    else:
        make_clone(case.source_repo, case.head, clone)
        rep.add(f"`make_clone` into `{clone}`: git init (no template), fetch --no-tags of `{case.head}` from "
                f"file://{case.source_repo}, detached checkout, FETCH_HEAD and .git/logs removed: "
                f"{time.monotonic() - t0:.1f} s.")
    head = gitsafe.run(clone, "rev-parse", "HEAD").stdout.strip()
    remotes = gitsafe.run(clone, "remote").stdout.split()
    rep.add(f"Clone HEAD `{head}` (matches head: {head == case.head}); remotes: {remotes or 'none'}; "
            f".git/logs exists: {(clone / '.git' / 'logs').exists()}; "
            f"FETCH_HEAD exists: {(clone / '.git' / 'FETCH_HEAD').exists()}.",
            "LFS: the harness's git (rr/gitsafe.py) turns every filter driver off, so LFS-tracked files stay "
            "pointer files.")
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
    rep.h("5. Build state: the run's CARGO_HOME; "
          + ("the warm template's build output" if a.warm else "no build output copied"))
    cargo_home = root / S.CARGO_HOME_DIR
    # A warm run's CARGO_HOME was restored with the clone in step 2; it is checked below like a fresh copy.
    copies = [] if a.warm else CH.private_cargo_home(cargo_home, a.cargo_cache)
    rep.add(f"CARGO_HOME `{cargo_home}` (the run's own; ~/.cargo itself is neither readable nor writable under the "
            f"profile but for `~/.cargo/bin`, the rustup proxies, read only). RUSTUP_HOME `{SB.HOME / '.rustup'}`, "
            "read only. HOME is the run root's `home/`, so SwiftPM, clang and git user state lands in the run.")
    if a.warm:
        rep.add(f"- Registry and git caches: the warm template's CARGO_HOME, restored in step 2 (`{a.cargo_cache}` "
                "not copied).")
    elif not copies:
        rep.add(f"- Registry and git caches: `{a.cargo_cache}` holds neither; CARGO_HOME is empty.")
    for c in copies:
        rep.add(f"- `{c.source}`: {c.size_kib / 1048576:.2f} GiB ({c.size_kib} KiB by du, {c.du_s:.1f} s to "
                f"measure); `cp -Rc` into `{c.dest}` in {c.copy_s:.1f} s (clonefile: no data copied).")
    _check_cargo_git(cargo_home, forbidden, review_ts, case.review_start, rep)
    tracked = tracked_files(clone, ".")
    tracked_top = {t.split("/", 1)[0] for t in tracked}
    present = [n for n in BUILD_DIRS if os.path.lexists(clone / n)]
    in_clone = (", ".join(f"`{n}` ({'tracked by the head' if n in tracked_top else 'NOT tracked'})"
                          for n in present) if present else "no `cargo-target`, no `DerivedData`")
    if a.warm:
        rep.add("- Build output: the warm template's, restored in step 2: what the zone's own tests at head built in "
                "this clone at this same path under --prerun-save (no worktree's output, no later commit). In the "
                f"clone now: {in_clone}. Cargo and SwiftPM reuse it, because the clone and CARGO_HOME sit at the "
                "paths it was built at and cp -Rpc kept the mtimes; the reviewer's first build compiles only what "
                "the head's tests did not.")
    else:
        rep.add("- Build output: none copied into the clone, from any worktree (rr/cargohome.py docstring). In the "
                f"clone now: {in_clone}. "
                "So the run compiles the product cold: third-party crates from the copied registry sources, offline "
                "(CARGO_NET_OFFLINE=true), the product's crates and Swift packages from the checkout. The worktrees "
                "that hold build output (the case's own, the lane's exchange worktree) built it after the reviewed "
                "head, and none of it would be reused: cargo fingerprints a registry crate by the path of its source, "
                "which the private CARGO_HOME changes, and SwiftPM ties a build to its folder (codeteam "
                "zone/zone.mk:16-17). The cost: a review spends part of its time cap compiling.")
    stray = [n for n in present if n not in tracked_top]
    # A warm clone holds the template's untracked build folders by design; a cold one must hold none.
    if stray and not a.warm:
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
    try:
        # The template (layer 9 holds the stand-in) is what step 11 fingerprints; the run gets the same text with
        # layer 9 naming the terminals that exist now, so the fingerprint does not depend on which are open.
        template = SB.build_profile(home, SB.MINILLM_PORT, extra)
    except SB.ProfileOverlap as e:
        # The per-user write grant would cover (or sit inside) the answers, the cases or the home folder: the run
        # could write where it must not even read. A leak, not a setup failure.
        raise _Leak(f"sandbox profile refused: {e}") from e
    ttys = SB.existing_ttys()
    # Same arguments as the template, so a ProfileOverlap would already have been raised above.
    profile_text = SB.build_profile(home, SB.MINILLM_PORT, extra, ttys=ttys)
    profile = root / "sandbox.sb"
    S.safe_write(profile, profile_text.encode(), root)
    if SB.read_allowed(a.answers.resolve(), home, extra):
        raise _Leak(f"answers file {a.answers} is readable under the profile")
    claude = S.claude_binary(S.CLAUDE_LINK, home)
    rep.add(f"Profile `{profile}` ({len(profile_text.encode())} bytes; run folders passed as parameters RUN_ROOT="
            f"`{root}`, RUN_TMP=`{run_tmp}`; the results folder is not among them). Home folder `{home}`, readable "
            f"only where layer 5 says; outbound TCP only to port {SB.MINILLM_PORT} (MiniLLM, `{SB.MINILLM_URL}`); "
            f"writes only in the two run folders, device files, the per-user T and C folders "
            f"`{SB.per_user_dir()}/T` and `{SB.per_user_dir()}/C` (Swift's build service and xcrun write there) and "
            "the pseudo-terminal devices /dev/ptmx and /dev/ttysNNN (the product's test watcher runs tests under a "
            f"pseudo-terminal); read and write denied for the {len(ttys)} terminals that existed at setup (layer 9: "
            "another session's terminal). The fingerprinted text is the template, with the stand-in "
            f"`{SB.TTY_STANDIN}` in place of that list:", "")
    rep.block(profile_text, "scheme")
    env = S.run_env(case.zone, ml.env, root, run_tmp, home)
    # Resolved before install() so the report names the real swift; after install the shim is first on PATH and
    # would resolve to itself.
    real_swift = swiftshim.real_swift(env.get("PATH", ""))
    shim = swiftshim.install(root, env)
    rep.add("", f"Swift shim `{shim}`, first on the run's PATH, wraps `{real_swift}`: "
            "adds --disable-sandbox (SwiftPM's own sandbox-exec cannot nest inside the run's) and "
            '--cache-path "$HOME/swiftpm-cache" (the run\'s copy of the SwiftPM repository cache) to swift build, '
            "test, run and package, passes everything else through.")
    # The network is closed: SwiftPM resolves third-party packages from a copy of the machine's repository cache in
    # the run's HOME, and the run's ~/.gitconfig sends each cached URL to its copy. The copies stay inside the run
    # root, so step 10's scan reads them too.
    spm_copied, spm_text = swiftpmcache.install(root, a.swiftpm_cache)
    spm_dst = root / S.RUN_HOME_DIR / swiftpmcache.CACHE_DIR / swiftpmcache.REPOS_DIR
    spm_moot = swiftpmcache.left_out(a.swiftpm_cache)
    spm_bare = swiftpmcache.without_rewrite(spm_copied, spm_text)
    rep.add("", f"SwiftPM cache: {len(spm_copied)} repositories copied (cp -Rc, copy-on-write) from "
            f"`{a.swiftpm_cache}` to `{spm_dst}`; `{root / S.RUN_HOME_DIR / '.gitconfig'}` rewrites each one's "
            "origin URL, with and without .git, to its copy.",
            "- left out, the product's own split repos (they can hold commits later than the case): "
            + (", ".join(f"`{n}`" for n in spm_moot) or "none"),
            "- copied with no origin URL, so no rewrite (SwiftPM cannot reach them through the closed network): "
            + (", ".join(f"`{p.name}`" for p in spm_bare) or "none"))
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
            f"sandbox's \"{DENIED}\"; xcrun's cache-write lines (from /usr/bin/swift and /usr/bin/make; its lookup "
            "cache lives in the per-user T and C folders, which the run may write, so they are not expected) are left "
            "out of "
            "the judgement:")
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
    # The SwiftPM cache copies under the run's HOME are scanned, not skipped like CARGO_HOME: copy_repositories leaves
    # the product's moot-* repos out by folder name only, and no other check reads the repos it copies.
    shits = S.scan_for_shas(root, clone, forbidden, skip=[cargo_home])
    rep.add("Every run-root file outside the clone's checkout and the run's CARGO_HOME (third-party; its git "
            "databases checked in step 5), plus `<clone>/.claude/`, scanned (the SwiftPM cache copies under the "
            "run's HOME are included) for every hex token of 7 to 40 digits "
            f"that is a prefix of a forbidden SHA: {shits or 'no hit'}."
            + (" The warm template's build output in the clone is not scanned: the head's own tests made it."
               if a.warm else ""))
    if shits:
        raise _Leak(f"forbidden SHA prefix in setup files: {shits}")

    # 11. fingerprint and model line
    rep.h("11. Fingerprint and model line")
    harness = harness_texts(S.VERDICT_ONLY_LINE, template, disallowed)
    fp = fingerprint(build.agent_file, build.copied, ml.model_field, ml.effort_field, harness)
    rep.add(f"Model line: model `{ml.model_field}`, effort `{ml.effort_field}`, env {ml.env or '{}'}, "
            f"effort label `{ml.effort_label}` (R5).",
            f"Fingerprint `{fp}` over the built agent file, {len(build.copied)} files "
            f"({', '.join(n for n, _ in file_names(build.agent_file, build.copied)[:3])}, ...), model, effort, and "
            "the harness texts: the verdict-only line, the sandbox profile template (layer 9's stand-in in place of "
            "the terminals listed at setup), the swift shim (its template, before the "
            "real swift's path is filled in), the --disallowedTools list.")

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
        "cap_s": a.cap, "fingerprint": fp, "effort_label": ml.effort_label,
        # Not fingerprinted: tells a warm run's results from a cold run's (the template folder, or null).
        "warm": str(a.warm) if a.warm else None}, indent=1) + "\n").encode(), root)

    if a.prerun_save:
        # The warm template: the zone's tests at head (both ports where the zone has them), under the run's sandbox
        # and environment, no model and no token. Then the clone (without the installed .claude/) and CARGO_HOME move
        # into the template folder; --warm runs copy them back to these same paths, so cargo and SwiftPM reuse the
        # build.
        rep.h("Prerun: warm template")
        pargv = SB.sandbox_argv(profile, root, run_tmp, ["/bin/sh", "-c", warm.zone_test_command(case.zone)])
        st = warm.prerun_save(a.prerun_save, pargv, clone, cargo_home, env, a.cap,
                              {"case": case.id, "head": case.head, "zone": case.zone})
        rep.add(f"Prerun (`{warm.zone_test_command(case.zone)}` in the clone, under the profile, cap {a.cap:.0f} s; "
                f"no model): {st['status']}, exit {st['returncode']}, swift_rc {st['swift_rc']}, rust_rc "
                f"{st['rust_rc']}, {st['elapsed_s']:.0f} s; template in `{a.prerun_save}` (clone, cargo-home, "
                "prerun.log, status.json).")
        return _prerun_outcome(st, rep)

    if not a.live:
        rep.add("", "Setup-only: the command was not run.")
        return 0

    # Live: not to be used until Bob approves the case list.
    return _live_run(argv, a.cap, cwd=clone, env=env, results_dir=results_dir, command_path=root / "command.json",
                     fingerprint=fp, case=case.id, effort_label=ml.effort_label, rep=rep)


def _prerun_outcome(st: dict, rep: Report) -> int:
    """Report the prerun's classification; marked or unchecked templates cannot be used by --warm."""
    rep.add(f"Prerun ({st['status']}).")
    if st["status"] == ptyrefused.PTY_REFUSED:
        rep.add("A pseudo-terminal open failed inside the sandbox during the prerun. The known cause is layer 9 "
                "(K-22: a number listed at setup was freed and handed out again); a machine out of ptys leaves "
                "the same sign.",
                "Either way this is not the model's doing: the template is marked and --warm refuses it. "
                "Re-run --prerun-save with a fresh setup into a new folder.",
                *st["pty_refused"])
        return ptyrefused.EXIT_PTY_REFUSED
    if st["status"] == ptyrefused.PTY_UNCHECKED:
        rep.add("The prerun.log could not be read back, so --warm refuses the template. "
                "Re-run --prerun-save with a fresh setup into a new folder.")
        return 5
    return 0


def _live_run(argv, cap_s: float, *, cwd: Path, env: dict[str, str], results_dir: Path, command_path: Path,
              fingerprint: str, case: str, effort_label: str, rep: Report) -> int:
    """Run once, record the tool-output pty check, and report whether the result can be scored."""
    rep.h("13. Live run")
    dfd = R.make_dir(results_dir.parent, results_dir.name)
    try:
        R.write_new(dfd, "command.json", command_path.read_bytes())
        so = R.create(dfd, "stream.jsonl")
        se = R.create(dfd, "stderr.log")
        try:
            res = run_capped(argv, cap_s, cwd=cwd, env={**env, **S.auth_env()}, stdout=so, stderr=se)
        finally:
            os.close(so)
            os.close(se)
        try:
            stream = R.read_file(dfd, "stream.jsonl")
        except R.ResultsError:
            stream = None
        record = ptyrefused.result_record(res, stream, fingerprint=fingerprint, case=case, effort_label=effort_label)
        R.write_new(dfd, "result.json", (json.dumps(record) + "\n").encode())
    finally:
        os.close(dfd)
    rep.add(f"Status {record['status']}, exit {res.returncode}, {res.elapsed_s:.1f} s; output in `{results_dir}`.")
    if record["status"] == ptyrefused.PTY_REFUSED:
        rep.add("A pseudo-terminal open failed inside the sandbox. The known cause is layer 9 (K-22: a number "
                "listed at setup was freed and handed out again); a machine out of ptys leaves the same sign.",
                "Either way this is not the model's doing: not scored. Re-run the case with a fresh setup.",
                *record["pty_refused"])
        return ptyrefused.EXIT_PTY_REFUSED
    if record["status"] == ptyrefused.PTY_UNCHECKED:
        rep.add("The stream could not be read back, so the run is not scored.")
    return 0 if record["status"] == "normal" else 5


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
