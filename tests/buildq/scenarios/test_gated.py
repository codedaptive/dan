# codechi:test zut
import pytest

from dan.buildq.slot.client import with_jobs
from dan.buildq.slot.gated import gated
from dan.failures.read_faults import read_faults
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path

LEVELS = ["zut", "zit", "rit"]


@pytest.mark.parametrize("args, levels, expected", [
    pytest.param(["--help", "prove"], None, True, id="help-before-verb-gated"),
    pytest.param(["-V", "tests-for", "lib/x.py"], None, True, id="version-before-verb-gated"),
    pytest.param(["prove", "--help"], None, False, id="help-ungated"),
    pytest.param(["prove", "-h"], None, False, id="short-help-ungated"),
    pytest.param(["prove", "--version"], None, False, id="prove-version-ungated"),
    pytest.param(["prove", "-V"], None, False, id="prove-short-version-ungated"),
    pytest.param(["prove", "--level", "zut", "--plan"], None, False, id="plan-ungated"),
    pytest.param(["--plan", "prove"], None, True, id="plan-before-verb-gated"),
    pytest.param(["prove", "--level", "zut"], None, True, id="plain-prove-gated"),
    pytest.param(["prove", "--level", "zut", "--", "--plan"], None, True, id="plan-after-separator-gated"),
    pytest.param(["tests-for", "lib/x.py", "--json"], None, True, id="tests-for-json-gated"),
    pytest.param(["tests-for", "--help"], None, False, id="tests-for-help-ungated"),
    pytest.param(["tests-for", "-h"], None, False, id="tests-for-short-help-ungated"),
    pytest.param(["tests-for", "--version"], None, False, id="tests-for-version-ungated"),
    pytest.param(["tests-for", "-V"], None, False, id="tests-for-short-version-ungated"),
    pytest.param(["tests-for", "lib/x.py", "--plan"], None, True, id="tests-for-plan-gated"),
    pytest.param(["tests-for", "--level", "zut", "lib/x.py"], None, True, id="tests-for-level-gated"),
    pytest.param(["tests-for", "lib/x.py", "--", "--help"], None, True, id="tests-for-help-after-separator-gated"),
    pytest.param(["proven", "--json"], None, False, id="proven-ungated"),
    pytest.param(["show", "20261219-190114"], None, False, id="show-ungated"),
    pytest.param(["prove", "--level", "bogus"], LEVELS, False, id="unknown-level-ungated"),
    pytest.param(["prove", "--level=bogus"], LEVELS, False, id="unknown-level-equals-ungated"),
    pytest.param(["prove", "--level", "zut"], LEVELS, True, id="zut-gated"),
    pytest.param(["prove", "--level", "zit"], LEVELS, True, id="zit-gated"),
    pytest.param(["prove", "--level=rit"], LEVELS, True, id="rit-gated"),
    pytest.param(["prove", "--level", "validation"], LEVELS, False, id="undeclared-validation-ungated"),
    pytest.param(["prove", "--level", "validation"], [*LEVELS, "validation"], True, id="declared-validation-gated"),
    pytest.param(["prove", "--level", "bogus"], None, True, id="no-levels-known-gated"),
    pytest.param(["prove", "--level", "bogus"], [], True, id="empty-levels-gated"),
    pytest.param(["prove", "--", "--level", "bogus"], LEVELS, True, id="level-after-separator-gated"),
    pytest.param(["prove"], LEVELS, True, id="no-level-gated"),
    pytest.param(["prove", "--level", "bogus", "--level", "zut"], LEVELS, True, id="unknown-then-declared-gated"),
    pytest.param(["prove", "--level", "zut", "--level", "bogus"], LEVELS, True, id="declared-then-unknown-gated"),
    pytest.param(["prove", "--level", "bogus", "--level", "other"], LEVELS, False, id="all-unknown-ungated"),
])
def test_gated_ccjin(args, levels, expected):
    assert gated("ccjin", args, levels) is expected


@pytest.mark.parametrize("args, expected", [
    pytest.param(["check"], True, id="check"),
    pytest.param(["check", "--json", "--rules", "r", "--base", "b", "x.py"], True, id="check-json"),
    pytest.param(["check", "--", "--help"], True, id="help-after-separator"),
    pytest.param(["--version"], False, id="version"),
    pytest.param(["-V"], False, id="short-version"),
    pytest.param(["--help"], False, id="help"),
    pytest.param(["check", "--help"], False, id="check-help"),
    pytest.param(["fmt"], False, id="fmt"),
])
def test_gated_cctao(args, expected):
    assert gated("cctao", args) is expected


@pytest.mark.parametrize("args, expected", [
    pytest.param(["check"], True, id="check-gated"),
    pytest.param(["-C", "dir", "check"], True, id="valued-dir-check-gated"),
    pytest.param(["--config", "k=v", "build"], True, id="valued-config-build-gated"),
    pytest.param(["--color", "always", "test"], True, id="valued-color-test-gated"),
    pytest.param(["-Z", "unstable-options", "clippy"], True, id="valued-z-clippy-gated"),
    pytest.param(["c"], True, id="c-gated"),
    pytest.param(["clippy"], True, id="clippy-gated"),
    pytest.param(["+stable", "clippy"], True, id="stable-clippy-gated"),
    pytest.param(["clippy", "--all-targets", "--", "-D", "warnings"], True, id="clippy-all-targets-gated"),
    pytest.param(["check", "--manifest-path", "x/Cargo.toml"], True, id="check-manifest-path-gated"),
    pytest.param(["check", "--", "--version"], True, id="check-version-after-separator-gated"),
    pytest.param(["build"], True, id="build-gated"),
    pytest.param(["check", "--help"], False, id="check-help-ungated"),
    pytest.param(["clippy", "--version"], False, id="clippy-version-ungated"),
    pytest.param(["check", "-V"], False, id="check-short-version-ungated"),
    pytest.param(["metadata"], False, id="metadata-ungated"),
    pytest.param(["locate-project", "--workspace"], False, id="locate-project-ungated"),
])
def test_gated_cargo(args, expected):
    assert gated("cargo", args) is expected


@pytest.mark.parametrize("name, args, env, expected", [
    pytest.param("cctao", ["check"], {},
                 {"CARGO_BUILD_JOBS": "4", "RUST_TEST_THREADS": None, "RAYON_NUM_THREADS": "4", "GOMAXPROCS": "4"}, id="cctao-default"),
    pytest.param("cctao", ["check"], {env_name("CODETEAM_JOBS_PER_SLOT"): "3"},
                 {"CARGO_BUILD_JOBS": "3", "RUST_TEST_THREADS": None, "RAYON_NUM_THREADS": "3", "GOMAXPROCS": "3"}, id="cctao-jobs-per-slot"),
    pytest.param("cctao", ["check"], {"RAYON_NUM_THREADS": "2"},
                 {"CARGO_BUILD_JOBS": "4", "RUST_TEST_THREADS": None, "RAYON_NUM_THREADS": "2", "GOMAXPROCS": "4"}, id="cctao-caller-kept"),
    pytest.param("cargo", ["test"], {},
                 {"CARGO_BUILD_JOBS": "4", "RUST_TEST_THREADS": "4", "RAYON_NUM_THREADS": None, "GOMAXPROCS": None}, id="cargo-default"),
    pytest.param("cargo", ["test"], {env_name("CODETEAM_JOBS_PER_SLOT"): "3"},
                 {"CARGO_BUILD_JOBS": "3", "RUST_TEST_THREADS": "3", "RAYON_NUM_THREADS": None, "GOMAXPROCS": None}, id="cargo-jobs-per-slot"),
    pytest.param("cargo", ["test"], {env_name("CODETEAM_JOBS_PER_SLOT"): "3", "RUST_TEST_THREADS": "1"},
                 {"CARGO_BUILD_JOBS": "3", "RUST_TEST_THREADS": "1", "RAYON_NUM_THREADS": None, "GOMAXPROCS": None}, id="cargo-caller-kept"),
])
def test_with_jobs_env(ports, name, args, env, expected):
    ports.env = dict(env)
    original_args = args.copy()
    assert with_jobs(ports, name, args) == original_args
    assert args == original_args
    assert {key: ports.env.get(key) for key in expected} == expected


@pytest.mark.parametrize("name,args,land,location,refused", [
    pytest.param("ccjin", ["prove"], "jin = 0", "team", True, id="prove"),
    pytest.param("ccjin", ["--help", "prove"], "jin = 0", "team", True, id="flag-before-verb"),
    pytest.param("ccjin", ["run", "x", "--help"], "jin = 0", "team", True, id="run-later-flag"),
    pytest.param("ccjin", ["run"], "jin = 0", "team", True, id="run"),
    pytest.param("ccjin", ["tests-for"], "jin = 0", "team", True, id="tests-for"),
    pytest.param("ccjin", ["prove", "--plan"], "jin = 0", "team", True, id="prove-plan"),
    pytest.param("ccjin", ["prove", "--help"], "jin = 0", "team", False, id="prove-help"),
    pytest.param("ccjin", ["prove", "-h"], "jin = 0", "team", False, id="prove-short-help"),
    pytest.param("ccjin", ["prove", "--version"], "jin = 0", "team", False, id="prove-version"),
    pytest.param("ccjin", ["tests-for", "--help"], "jin = 0", "team", False, id="tests-for-help"),
    pytest.param("ccjin", ["tests-for", "--version"], "jin = 0", "team", False, id="tests-for-version"),
    pytest.param("ccjin", ["run", "-h"], "jin = 0", "team", False, id="run-short-help"),
    pytest.param("ccjin", ["run", "-V"], "jin = 0", "team", False, id="run-short-version"),
    pytest.param("ccjin", ["prove", "--", "--plan"], "jin = 0", "team", True, id="plan-after-separator"),
    pytest.param("ccjin", ["--version"], "jin = 0", "team", False, id="version"),
    pytest.param("ccjin", ["-V"], "jin = 0", "team", False, id="short-version"),
    pytest.param("ccjin", ["--help"], "jin = 0", "team", False, id="bare-help"),
    pytest.param("ccjin", ["show"], "jin = 0", "team", False, id="show"),
    pytest.param("ccjin", ["status"], "jin = 0", "team", False, id="status"),
    pytest.param("ccjin", ["checks"], "jin = 0", "team", False, id="checks"),
    pytest.param("ccjin", ["proven"], "jin = 0", "team", False, id="proven"),
    pytest.param("ccjin", ["prove"], "jin = 2", "team", False, id="jin-two"),
    pytest.param("ccjin", ["prove"], "", "team", False, id="jin-missing"),
    pytest.param("ccjin", ["prove"], 'jin = "0"', "team", False, id="jin-string"),
    pytest.param("ccjin", ["prove"], "jin = false", "team", False, id="jin-false"),
    pytest.param("ccjin", ["prove"], None, "team", False, id="land-not-table"),
    pytest.param("ccjin", ["prove"], "jin = 0", "unset", False, id="manifest-unset"),
    pytest.param("ccjin", ["prove"], "jin = 0", "missing", False, id="manifest-missing"),
    pytest.param("ccjin", ["prove"], "jin = [", "team", False, id="bad-toml"),
    pytest.param("cargo", ["test"], "jin = 0", "team", False, id="other-tool"),
    pytest.param("ccjin", ["prove"], "jin = 0", "outside-team", False, id="outside-team"),
    pytest.param("ccjin", ["prove"], "jin = 0", "default-root", True, id="default-root"),
    pytest.param("ccjin", ["prove"], "jin = 0", "default-root-outside", False, id="default-root-outside"),
    pytest.param("ccjin", ["prove"], "jin = 0", "cwd-without-git", True, id="cwd-without-git"),
    pytest.param("ccjin", ["prove"], "jin = 0", "cwd-without-git-outside", False, id="cwd-without-git-outside"),
    pytest.param("ccjin", ["prove"], "jin = 0", "root-unset-variable", False, id="root-unset-variable"),
    pytest.param("ccjin", ["prove"], "jin = 0", "root-not-text", False, id="root-not-text"),
    pytest.param("ccjin", ["prove"], "jin = 0", "root-relative", False, id="root-relative"),
])
def test_jin_off(ports, capsys, request, name, args, land, location, refused):
    from dan.buildq.slot.jin_off import jin_off

    manifest = ports.home / "example.toml"
    if location != "unset":
        ports.env[env_name("CODETEAM_MANIFEST")] = str(manifest)
    if location not in ("unset", "missing"):
        root = ports.home / "team"
        ports.cwd = {
            "team": root / "checkout",
            "outside-team": ports.home / "elsewhere" / "repo",
            "default-root": ports.home / "devlop" / "team-example" / "checkout",
            "default-root-outside": ports.home / "elsewhere" / "repo",
            "cwd-without-git": root / "plain",
            "cwd-without-git-outside": ports.home / "elsewhere" / "plain",
            "root-unset-variable": root / "checkout",
            "root-not-text": root / "checkout",
            "root-relative": root / "checkout",
        }[location]
        ports.files.ensure_folder(ports.cwd)
        if not location.startswith("cwd-without-git"):
            ports.git.init(str(ports.cwd))
    if location != "missing":
        prefix = f'worktree_root = "{root}"\n' if location not in (
            "unset", "default-root", "default-root-outside") else ""
        if location == "root-unset-variable":
            prefix = 'worktree_root = "$UNSET_TEAMS/team"\n'
        elif location == "root-not-text":
            prefix = "worktree_root = 5\n"
        elif location == "root-relative":
            prefix = 'worktree_root = "teams/team"\n'
        ports.files.write_text(manifest, prefix + ("land = 1\n" if land is None else f"[land]\n{land}\n"))
    result = jin_off(ports, name, args)
    if refused:
        assert isinstance(result, str)
        assert result.startswith("ccdan slot: ") and "jin = 0" in result
        verb = {"flag-before-verb": "prove", "run-later-flag": "run"}.get(request.node.callspec.id, args[0])
        assert f"ccjin {verb} refused: [land] jin = 0" in result and str(manifest) in result
        assert "\n" not in result and "\r" not in result
    else:
        assert result is None
    fault_lines = [line for line in capsys.readouterr().err.splitlines() if "jin-off-root-unknown" in line]
    fault_roots = {"root-unset-variable": "team root '$UNSET_TEAMS/team',", "root-not-text": "team root 5,",
                   "root-relative": "team root 'teams/team',"}
    assert len(fault_lines) == (1 if location in fault_roots else 0)
    if location in fault_roots:
        assert "tool fault jin-off-root-unknown" in fault_lines[0]
        assert str(manifest) in fault_lines[0]
        assert fault_roots[location] in fault_lines[0]
    records = read_faults(ports.files, fault_log_path(ports.home), 0, float("inf"))
    assert len(records) == (1 if location in fault_roots else 0)
    if location in fault_roots:
        assert records[0].tool == "ccdan"
        assert records[0].reason == {
            "root-unset-variable": f"jin-off-root-unknown: team root '$UNSET_TEAMS/team' in {manifest}",
            "root-not-text": f"jin-off-root-unknown: team root 5 in {manifest}",
            "root-relative": f"jin-off-root-unknown: team root 'teams/team' in {manifest}",
        }[location]
