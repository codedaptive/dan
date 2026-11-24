from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs

# Stage 2 runs its integration steps with both set in the environment (D360); a printed command exports them itself
# inside a subshell: every part of a compound command (a RIT step's `export ...; make ...`) sees them, since a prefixed
# assignment binds to `export` only in bash and zsh, and nothing leaks into a shell that runs the command by hand. The
# `)` goes on a line of its own, always: a step command ending in a `#` comment would otherwise swallow it, and telling
# a comment from a `#` inside quotes needs a shell parser. The space after `(` and the newline before `)` keep both as
# words of their own when the command is split with shlex.
_IN_ENV = "( export GROUP=integration CODETEAM_TEST_GROUP=integration; {}\n)"
# A refused check is a G7 failure (SPEC v5.5 §8 step 3, S-54): its error's <path>:<line> picks the squash that goes
# back, the same attribution as a failing test's. A check that could not run names no line and says nothing about the
# code, so it sends no squash back: the verdict waits for the orchestrator (lead's ruling from S-54). Every error's
# place goes to land-verdict fail wherever it falls: the verdict sends back each squash whose changed lines lie on its
# path and, when none does, files a fix-forward for the zone that owns the failing code, and that failure does not
# fail the landing (moot fact d038886d). Only an error's place is given: a warning in the output is not what failed.
# A G7 failure that names no place (a check's or a test step's) lies on no squash, and fail refuses it (exit 2): with no
# placed failure the verdict is pass, else fail with the placed ones; each placeless one is filed to orc as a finding
# once the landing is published, and holds nothing (Orc #15534); finding sends orc its FIX-FORWARD request.
_CHECK_GUIDE = ("G7: a check step that prints \"the check could not run:\" names no code: hold the verdict and tell "
                "the orchestrator; otherwise give every error's <path>:<line> (not a warning's) to land-verdict fail "
                "as a --failure, wherever it falls (\"G7 check: fails in <folder>\" lines name the reached folders "
                "the errors fall in; \"G7 check: the failure names no reached folder\" says none does): the verdict "
                "sends back each squash whose changed lines lie on its path and, when none does, files a fix-forward "
                "for the zone that owns the failing code (the orchestrator on a tie or with no owner), and that "
                "failure does not fail the landing (the batch lands through G8); a G7 failure, a check's or a test "
                "step's, that names no <path>:<line> lies on no squash, and land-verdict fail refuses a --failure "
                "without one (exit 2): when no failure has a place, give the pass verdict; when some do, fail with "
                "those; either way, once the landing is published, file each placeless failure to orc as a finding "
                "on a change it published: finding <change> --zone orc --where \"G7\" --severity 2 --kind test "
                "--what \"<its first error line>\"; it holds nothing")


def g7_commands(team: Team, folder: Path, base: str, paths: list[str]) -> list[dict]:
    """The commands G7 runs for a landing that reaches `paths`, printed for Nagatha and returned as
    [{"step", "command"}]. The zones are g7_owner_zones'; when it gives None, production's reach from base,
    joined with the reach of _code_read_view's team and paths when paths hold code-read documents (code_read_docs).
    The check slot's step comes first (_check_steps, g7_check_step: one g7-check over the folders reached, a g7-check
    per folder for a make-only team): with owner zones, for those joined with reach over the changed paths that are
    not documents (the zones holding such a path and every zone whose package depends on one, directly unless [land]
    reach is "chain"), else for the zones. Then the integration test steps for the zones,
    production's zone_steps with the arguments the queue run's recheck_steps gives it, but with _code_read_view's
    team and paths. Each command runs in a subshell that exports GROUP=integration and
    CODETEAM_TEST_GROUP=integration, so all of it sees them and the shell that runs it keeps neither; the closing
    `)` is on a line of its own. Each command prints verbatim, with no indent, between a line
    "--- G7 step <i> of <n>: <step> ---" and a line "--- end of G7 step <i> ---". When there are check steps, one
    more line says that a check step that could not run names no code, so the verdict is held and the orchestrator
    told; that otherwise every error's <path>:<line> goes to land-verdict fail as a --failure wherever it falls, the
    verdict sending back each squash whose changed lines lie on its path and filing a fix-forward, which does not fail
    the landing, when none does; and that a G7 failure naming no place lies on no squash and land-verdict fail
    refuses it, so with no placed failure the verdict is pass, else fail with the placed ones, and each placeless
    one is filed to orc after the publish (`finding <change> --zone orc --where "G7" --severity 2 --kind test`).
    No paths, or no steps: one line that no integration tests reach, and []."""
    checks, steps = [], []
    if paths:
        step_team, step_paths = _code_read_view(team, paths)
        zones = host.g7_owner_zones(team, folder, paths)
        owned = zones is not None
        if not owned:
            zones = host.reach(team, folder, paths, base=base)
            if step_team is not team:
                zones = sorted(set(zones) | set(host.reach(step_team, folder, step_paths, base=base)))
        checks = _check_steps(team, folder, base, paths, zones, owned)
        steps = checks + host.zone_steps(step_team, folder, zones, step_paths, in_scope=host.in_scope,
                                         zone_tests=host.zone_tests, test_folders=host.test_folders,
                                         rit_roots=host.rit_roots, lane_rec=host.lane_rec,
                                         lane_test_key=host.lane_test_key,
                                         repo_integration_steps=host.repo_integration_steps,
                                         zone_tool=str(host.HERE / "zone-tool"), test_template=host.TEST_TEMPLATE)
    if not steps:
        print("G7: no integration tests reach this landing")
        return []
    commands = [{"step": name, "command": _IN_ENV.format(command)} for name, command in steps]
    print(f"G7: run these commands in {folder}, and only these:")
    # Verbatim, not indented: a here-document terminator or a multiline quoted string must reach the shell unchanged
    # when the block is copied whole.
    for i, step in enumerate(commands, 1):
        print(f"--- G7 step {i} of {len(commands)}: {step['step']} ---")
        print(step["command"])
        print(f"--- end of G7 step {i} ---")
    if checks:
        print(_CHECK_GUIDE)
    return commands


def _check_steps(team: Team, folder: Path, base: str, paths: list[str], zones: list[str], owned: bool) -> list:
    """g7_check_step for the team's check slot: none when [land] check is "" (as in compile_steps) or the team has
    no slot. When zones are g7_owner_zones' (owned), the slot gets them joined with reach from base over the changed
    paths that are not documents (docs_only_suffixes, as g7_owner_zones tells them): the zones holding such a path
    and every zone whose package depends on one, directly unless [land] reach is "chain" (SPEC v5.5 §8 step 2: the
    kits that touch the changed kit). Reach runs only then, and only when such a path exists; else the slot gets
    zones as they are."""
    if team.c("check", None) == "":
        return []
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    if owned and (code := [path for path in paths if not path.endswith(docs)]):
        zones = sorted(set(zones) | set(host.reach(team, folder, code, base=base)))
    return host.g7_check_step(team, folder, zones) or []


def _code_read_view(team: Team, paths: list[str]) -> tuple[object, list[str]]:
    """The team and paths zone_steps gets, and whose reach g7_commands adds to team's when g7_owner_zones gives None: team and paths themselves when
    no path is a code-read document, else a _DocsAsCode view of team and paths without the plain documents, in their
    order.
    share/codeteam_zone_steps.py, codeteam_reaching_tests.py and test_folders tell documents from code by suffix alone:
    with the suffixes off, a code-read document reaches its zone's tests the way code does, and leaving the plain
    documents out of the paths keeps them reaching nothing themselves. The suffixes off also keep every tracked
    document as a naming node in codeteam_reaching_tests._nodes, so a document that names a code-read document can
    pull in the scripts that name it: the view can reach more than code would, never less."""
    code_read = host.code_read_docs(team, paths)
    if not code_read:
        return team, paths
    docs = tuple(team.c("docs_only_suffixes", [".md"]))
    return _DocsAsCode(team), [path for path in paths if path in code_read or not path.endswith(docs)]


class _DocsAsCode:
    """team with no docs_only_suffixes; every other config key and attribute is team's."""

    def __init__(self, team: Team) -> None:
        self._team = team

    def c(self, key: str, default: object = None) -> object:
        return [] if key == "docs_only_suffixes" else self._team.c(key, default)

    def __getattr__(self, name: str) -> object:
        return getattr(self._team, name)
