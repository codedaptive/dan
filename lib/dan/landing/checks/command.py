"""tool-check runs for a landing set's composed pins (--set), in the folder recorded for --wo, or at the current
folder's git top."""

from __future__ import annotations

from contextlib import ExitStack
from pathlib import Path

from dan.buildq.read_json import read_json
from dan.landing.checks.base_did_not_build import base_did_not_build
from dan.landing.checks.check_folder import check_folder
from dan.landing.checks.check_key import check_key
from dan.landing.checks.check_rules import check_rules
from dan.landing.checks.committed_root_files import committed_root_files
from dan.landing.checks.context import tool_check_base, tool_check_key
from dan.landing.checks.could_not_run import COULD_NOT_RUN, ENGINE_FAILED, CouldNotRun
from dan.landing.checks.full_tree_head import full_tree_head
from dan.landing.checks.git_lfs_missing import git_lfs_missing
from dan.landing.checks.head_before_check import head_before_check
from dan.landing.checks.off_merge import off_merge
from dan.landing.checks.own_check_paths import own_check_paths
from dan.landing.checks.rebased_paths import rebased_paths
from dan.landing.checks.record import own_diff_paths, record_tool_check
from dan.landing.checks.recorded_exit import recorded_exit
from dan.landing.checks.set_check import tool_check_set
from dan.landing.checks.tools import (
    cctao_check_run,
    check_command_run,
    print_tool_findings,
    report_at_top,
)
from dan.landing.checks.validated_report import CLEAN, COVERS_NOTHING, SECURITY_ONLY, validated_report
from dan.landing.findings.tools import record_tool_findings
from dan.landing.folders.checks import passing_tool_check
from dan.landing.folders.roots import missing_root_files
from dan.landing.folders.save_push_checkpoint import NOT_PUSHED, save_push_checkpoint
from dan.model.errors import GitError
from dan.ports.landing import LandingPorts
from dan.ports.landing_review import TextResult
from dan.ports.team import LandingTeam as Team


def cmd_tool_check(ports: LandingPorts, team: Team, a: object) -> None:
    """With a.set, exit with tool_check_set's result for that landing set, or 2 when PATHs or a.wo are given too.
    Otherwise run tool_check from anywhere in a.wo's recorded folder, taking relative paths from that folder.
    Without a recorded folder, run at the current folder's git top, refusing with exit 2 if rev-parse fails.
    Record findings and the result under a.wo's key (tool_check_key) and exit with the result."""
    name = getattr(a, "set", None)
    if name is not None:
        if a.paths or a.wo:
            ports.error(f"tool-check --set {name}: REFUSED: --set takes no PATH and no --wo")
            raise SystemExit(COULD_NOT_RUN)
        raise SystemExit(tool_check_set(ports, team, name))
    rec = read_json(ports.files, team.wo_file(a.wo)) if a.wo else None
    if isinstance(rec, dict) and "tree" in rec:
        top = Path(rec["tree"])
        paths = [p if Path(p).is_absolute() else str(top / p) for p in a.paths]
    else:
        try:
            git = ports.run_tool(["git", "rev-parse", "--show-toplevel"])
            why = f"git rev-parse --show-toplevel exited {git.returncode}: {git.stderr.strip()}" if git.returncode else ""
        except OSError as e:
            why = f"git rev-parse: {e}"
        if why:
            ports.output(f"tool-check: REFUSED: the check could not run: {why}")
            raise SystemExit(COULD_NOT_RUN)
        top = Path(git.stdout.strip())
        paths = a.paths
    raise SystemExit(tool_check(ports, team, top, a.wo, paths))


OWN_TREE = "own-tree: base did not build"
PASS = 0


def tool_check(ports: LandingPorts, team: Team, top: Path, wo: str | None, paths: list[str]) -> int:
    """Run cctao check at top on paths (cctao_check_run), with [land] check_rules (check_rules) as the rule
    file and tool_check_base's commit as the base, and return the exit: 0 for a valid run with exit 0, 1, 4 or 6,
    5 when cctao exits 5, 2 when the check could not run for any other cause. Everything goes to stdout. When [land]
    check_command is set, its argv with {base} replaced by that commit runs at the top in place of cctao
    (check_command_run), with no paths; its exit codes, report and stderr are read as cctao's (validated_report;
    "cctao" then means whichever ran), and check_rules is still the rule file named. Without explicit paths, cctao
    checks the files the request's own diff adds or changes, or the whole tree outside a request folder. A request
    with no such files passes without running cctao.

    Exit 0 prints "tool-check: clean". On exit 1, 4 or 6 under cctao each finding's path is made relative to the
    repository top (report_at_top: cctao gives it relative to the rule file's folder); check_command's paths are taken as
    already relative to the top. The report is recorded with record_tool_findings under tool_check_key(team, top, wo),
    at the rule file; then each severity-"error" finding is printed in report order as
    `<path>:<line> Reason: <rule> <what> (<kind>)`, or `<path> Reason: ...` when its line is null; then each
    covers_nothing entry as `<rule file> Reason: <rule> covers nothing (rule-file)`; then a last line naming the IDs:
    "tool-check: passes with security findings only" on 4, "tool-check: passes with rules that cover nothing" on 6,
    "tool-check: passes; rule findings warn" on 1. The check could not run when tool_check_base, cctao_check_run or
    check_command_run raises RuntimeError, validated_report refuses the run's exit or report, or the key or the
    recorder raises an Exception: then, after the last 12 lines of cctao's stdout and then of its stderr when cctao
    ran, the last line is "tool-check: REFUSED: the check could not run: <why>" (CouldNotRun.refuse), and the exit is
    5 when cctao exited 5, else 2. No findings are recorded when cctao's exit code or report is wrong.

    First the root files top lacks (missing_root_files) print as "tool-check: <top> lacks <files> that the repo has";
    then, under cctao, a missing rule file means the check could not run: "<rules> missing at the repository top"; and
    under cctao, a tracked file with filter=lfs and git-lfs off PATH means it could not run: "git-lfs not on PATH".
    When off_merge refuses a named member, the check cannot run or reuse a pass: the last line is
    "tool-check: REFUSED: the check could not run: <why>", the exit is 2 and nothing is recorded; a lookup that raises
    is a check that could not run. When cctao's exit 5 says a rule failed on the base (base_did_not_build), retry cctao
    once with --added-lines. In a sparse request folder the check runs in a full detached worktree of the repo holding
    only the request HEAD's commit, removed afterwards (check_folder), and the record names the root files that
    commit holds (committed_root_files); unsaved work in that folder, or a failure deciding that or listing them, is
    a check that could not run.
    A refusal from tool_check_base records nothing. Otherwise record_tool_check records the exit and mode
    (compare, own-tree: base did not build, own diff: no file to check, or check_command) for the request folder's join (G1).
    A pass line prints only after that: once the row is written, or when the folder has no work order record and so no
    row is due. When a due row was not written (uncommitted changes, HEAD unreadable or moved during the check, git
    or the write failing), no pass line prints, the last line is "tool-check: REFUSED: the check could not run: result
    not recorded: <why>", and a pass exits 2; a check that could not run keeps its exit. A path-limited run that
    leaves out part of the request's own diff keeps its exit, and its last line says it was not recorded
    (recorded_exit).

    Under cctao the run first reads check_key once (the rule file's hash and `cctao --version`) and records it, with
    added_lines, on each compare or own-tree row. In the request's own folder a recorded pass for HEAD^{tree} whose
    key still matches with added_lines False is reused with no explicit paths or when every path names a non-deleted
    file in the request's own diff. Reuse prints "tool-check: clean: reused the recorded pass ..." and returns 0
    without running cctao or recording."""
    rec = read_json(ports.files, team.wo_file(wo)) if wo else None
    if isinstance(rec, dict) and "workspace" in rec and rec.get("tree") == str(top):
        if save_push_checkpoint(ports, team, rec, "tool-check") == NOT_PUSHED:
            return NOT_PUSHED
    if why := off_merge(ports, team, top, wo):
        ports.output(f"tool-check: REFUSED: the check could not run: {why}")
        return COULD_NOT_RUN
    key = None
    if team.c("check_command", None) is None:
        key = check_key(ports, top, check_rules(ports, team))
        if _reused(ports, team, top, rec, paths, key):
            return PASS
    crates = roots = None
    head = head_before_check(ports, top)
    try:
        try:
            commit = full_tree_head(ports, rec, top, head)
            roots = None if commit is None else committed_root_files(ports, team, commit)
        except (GitError, OSError, RuntimeError) as e:
            raise CouldNotRun(str(e)) from e
        mode, last = _check(ports, team, top, wo, paths, commit)
        code = PASS
    except CouldNotRun as e:
        code = e.refuse(ports, "tool-check")
        if e.base_unreadable:
            return code
        mode, crates, last = e.mode, e.crates, None
    row_key = key | {"added_lines": mode == OWN_TREE} if key is not None and mode in ("compare", OWN_TREE) else None
    result = record_tool_check(ports, team, top, wo, paths, code, mode, did_not_build=crates, checked_head=head,
                               key=row_key, root_files=roots)
    return recorded_exit(ports, code, last, result)


def _reused(ports: LandingPorts, team: Team, top: Path, rec: object, paths: list[str], key: dict) -> bool:
    """Print the reuse line and return True for a matching pass on the request folder's tree with added_lines False.
    Explicit paths must all resolve to non-deleted files in the request's own diff relative to top."""
    if not isinstance(rec, dict) or rec.get("tree") != str(top):
        return False
    row = passing_tool_check(ports, team, rec, key=key | {"added_lines": False})
    if row is None:
        return False
    if paths:
        try:
            own = own_diff_paths(ports, team, top, tool_check_base(ports, team, top), rec.get("paths"),
                                 include_deleted=False)
        except RuntimeError:
            return False
        if not set(rebased_paths(ports, [str(top / p) for p in paths], top, Path("."))).issubset(own):
            return False
    ports.output(f"tool-check: clean: reused the recorded pass for tree {row['tree']} "
                 "(rules file, cctao version and added_lines unchanged)")
    return True


def _check(
    ports: LandingPorts, team: Team, top: Path, wo: str | None, paths: list[str], commit: str | None
) -> tuple[str, str]:
    """The check itself, in the full tree at commit when it is given: the mode that judged a pass and its pass line,
    not yet printed. Raises CouldNotRun when it could not run."""
    rules = check_rules(ports, team)
    command = team.c("check_command", None)
    lacks = missing_root_files(ports, team, top)
    if lacks:
        ports.output(f"tool-check: {top} lacks {', '.join(lacks)} that the repo has")
    base = unread = None
    try:
        base = tool_check_base(ports, team, top)
    except RuntimeError as e:
        unread = e
    with ExitStack() as stack:
        try:
            at = stack.enter_context(check_folder(ports, team, top, commit))
        except (GitError, OSError) as e:
            raise CouldNotRun(str(e)) from e
        if command is None and not ports.files.exists((at / rules)):
            raise CouldNotRun(f"{rules} missing at the repository top")
        if command is None and git_lfs_missing(ports, at):
            raise CouldNotRun("git-lfs not on PATH")
        mode = "compare"
        try:
            if unread is not None:
                failure = CouldNotRun(str(unread))
                failure.base_unreadable = True
                raise failure from unread
            if command is not None:
                mode = "check_command"
                r = check_command_run(ports, at, command, base)
            else:
                if not paths:
                    own = own_check_paths(ports, team, top, wo, base)
                    if own == []:
                        return ("own diff: no file to check",
                                "tool-check: clean: the request's own diff adds or changes no file")
                    paths = own or []
                paths = rebased_paths(ports, paths, top, at)
                r = cctao_check_run(ports, at, paths, rules, base)
                if r.returncode == ENGINE_FAILED and base_did_not_build(r.stdout):
                    mode = OWN_TREE
                    ports.output(f"tool-check: the base {base} did not build; judging the request's own lines (--added-lines)")
                    r = cctao_check_run(ports, at, paths, rules, base, added_lines=True)
        except RuntimeError as e:
            failure = CouldNotRun(str(e))
            failure.mode = mode
            raise failure from e
    try:
        return mode, _report(ports, team, top, wo, r, rules, command is None)
    except CouldNotRun as e:
        e.mode = mode
        raise


def _report(
    ports: LandingPorts, team: Team, top: Path, wo: str | None, r: TextResult, rules: str, cctao: bool
) -> str:
    """Validate the result of the run that judged the request, report its findings and return its pass line."""
    report = validated_report(r)
    if r.returncode == CLEAN:
        return "tool-check: clean"
    report, stdout = report_at_top(report, r.stdout, rules) if cctao else (report, r.stdout)
    return _record(ports, team, top, wo, r, report, stdout, rules)


def _record(
    ports: LandingPorts, team: Team, top: Path, wo: str | None, r: TextResult, report: dict, stdout: str, rules: str
) -> str:
    """Return the pass line after recording and printing findings for cctao exits 1, 4 and 6."""
    try:
        ids = record_tool_findings(ports, team, stdout, tool_check_key(ports, team, top, wo), rules=rules)
    except Exception as e:
        raise CouldNotRun(f"recording the findings failed: {e}", r.stderr, r.stdout) from e
    print_tool_findings(ports, report, rules)
    recorded = ", ".join(ids) or "none new"
    if r.returncode == SECURITY_ONLY:
        return f"tool-check: passes with security findings only (recorded: {recorded})"
    if r.returncode == COVERS_NOTHING:
        return f"tool-check: passes with rules that cover nothing (recorded: {recorded})"
    return f"tool-check: passes; rule findings warn (recorded: {recorded})"
