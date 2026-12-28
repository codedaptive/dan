# codechi:test rit
"""Validation clone and installed script freshness with in-memory files and processes."""
import hashlib
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest
from dan.landing.validation import check, install
from dan.landing.validation.remote_check import REMOTE_CHECK
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.testing.landing_jobs import isolate
from dan.testing.validation import validation_inputs


@pytest.fixture
def ports():
    return validation_inputs(now=lambda: "now", git=Mock(return_value=SimpleNamespace(returncode=0)),
                             root_links=Mock(), hang_settings=lambda cfg: {})


@pytest.fixture
def team(ports):
    team = SimpleNamespace(m={}, repo=ports.root, dir=ports.root, cfg={}, zones={}, manifest=ports.root / "team.toml")
    team.c = lambda key, default: team.cfg.get(key, default)
    return team


def test_installed_local_digest_and_missing(ports):
    a = {"local": True, "path": str(ports.root)}
    assert install.installed_land_check_digest(ports, a) == ""
    ports.files.ensure_folder(ports.root / ".git")
    ports.files.write(ports.root / ".git/land-check", b"old")
    assert install.installed_land_check_digest(ports, a) == "cba06b5736faf67e54b07b561eae94395e774c517a7d910a54369e1263ccfbd4"


def test_stale_local_script_is_reinstalled(ports, team):
    script = ports.root / "clone/.git/land-check"
    ports.files.ensure_folder(script.parent)
    ports.files.write_text(script, '#!/bin/sh\nh=$1; suite=$2; timeout=$3; fp=$4; want=$5\n')
    assert install.ensure_land_check(ports, team, {"local": True, "path": str(ports.root / "clone")}) is None
    assert ports.files.read_text(script) == REMOTE_CHECK
    ports.git.assert_not_called()


def test_current_local_script_does_not_install(ports, team):
    script = ports.root / "clone/.git/land-check"
    ports.files.ensure_folder(script.parent)
    ports.files.write_text(script, REMOTE_CHECK)
    with patch.object(install, "install_land_check") as write:
        assert install.ensure_land_check(ports, team, {"local": True, "path": str(ports.root / "clone")}) is None
    write.assert_not_called()


def test_digest_read_error_triggers_install(ports, team):
    a = {"local": True, "path": "clone"}
    with patch.object(install, "installed_land_check_digest", side_effect=OSError("read failed")), \
            patch.object(install, "install_land_check", return_value=None) as write:
        assert install.ensure_land_check(ports, team, a) is None
    write.assert_called_once_with(ports, team, a)


def test_stale_install_error_explains_recovery(ports, team):
    with patch.object(install, "install_land_check", return_value="write denied"):
        detail = install.ensure_land_check(ports, team, {"local": True, "path": "clone"})
    assert all(s in detail for s in ("stale", "write denied", "alpha-install"))


@pytest.mark.parametrize("existing", [False, True])
def test_clone_freshness_checked_before_push_only_for_missing_clone(ports, team, existing):
    clone = ports.root / "clone"
    if existing:
        ports.files.ensure_folder(clone / ".git")
    a = {"local": True, "host": "local", "path": str(clone), "suite": "tests"}
    order = Mock()
    order.ensure.return_value = None
    order.git.return_value = SimpleNamespace(returncode=0, stderr="")
    order.run.return_value = {"hash": "hash", "result": "pass"}
    ports.git = order.git
    with patch.object(check, "ensure_land_check", order.ensure), patch.object(check, "_drop_origin_refs"), \
            patch.object(check, "run_land_check", order.run):
        result = check.check_at(ports, team, a, "hash", "validation")
    assert result == {"hash": "hash", "result": "pass", "time": "now"}
    names = [c[0] for c in order.mock_calls if c[0] in ("ensure", "git", "run")]
    assert names == (["git", "ensure", "run"] if existing else ["ensure", "git", "ensure", "run"])
    assert "push" in order.git.call_args.args


@pytest.mark.parametrize("configured,local,deadline", [
    (None, False, False), (7, False, False), (None, True, False), (7, True, False),
    (None, False, True), (7, False, True),
])
def test_check_at_push_remote_timeout(ports, team, configured, local, deadline):
    team.m = {"land": {}, "env": {"TMPDIR": "/tmp"}}
    if configured is not None:
        team.m["land"]["git_remote_timeout_seconds"] = configured
    team.cfg = team.m["land"]
    team.root = ports.root
    ports.here = ports.root / "bin"
    ports.env = {}
    del ports.git
    clone = ports.root / "clone"
    a = {"host": "alpha", "path": str(clone), "suite": "tests"}
    if local:
        a["local"] = True
        ports.files.ensure_folder(clone / ".git")
        ports.files.write_text(clone / ".git/land-check", REMOTE_CHECK)
    digest = hashlib.sha256(REMOTE_CHECK.encode()).hexdigest().encode()
    ports.proc.programs["git"] = lambda inv: (121 if deadline and inv.argv[1] == "push" else 0, Result(0))
    ports.proc.programs["sh"] = lambda inv: (0, Result(0, b"toolchain"))
    ports.proc.programs["/bin/sh"] = lambda inv: (0, Result(0, b'{"hash":"hash","result":"pass"}'))
    ports.proc.programs[ports.own] = lambda inv: (0, Result(0, digest if "shasum -a 256" in inv.argv[-1]
                                                               else b'{"hash":"hash","result":"pass"}'))
    ports.proc.run = Mock(wraps=ports.proc.run)
    result = check.check_at(ports, team, a, "hash", "validation")
    calls = ports.proc.run.call_args_list
    pushes = [c for c in calls if c.args[0][:2] == ["git", "push"]]
    assert len(pushes) == 1
    assert pushes[0].kwargs.get("timeout") == (None if local else configured or 120)
    assert (str(clone) if local else f"alpha:{clone}") in pushes[0].args[0]
    if deadline:
        assert result["result"] == "error"
        assert result["detail"] == f"push to alpha timed out after {configured or 120}s"
        assert all(c.args[0][0] != ports.own for c in calls)
    else:
        assert result["result"] == "pass"


def test_missing_local_clone_install_failure_is_toolchain_without_a_push(ports, team):
    a = {"local": True, "host": "local", "path": str(ports.root / "clone"), "suite": "tests"}
    with patch.object(check, "ensure_land_check", return_value="stale: clone failed; alpha-install"), \
            patch.object(check, "run_land_check") as run:
        result = check.check_at(ports, team, a, "hash", "validation")
    assert result == {"hash": "hash", "result": "toolchain", "detail": "stale: clone failed; alpha-install",
                      "time": "now"}
    ports.git.assert_not_called()
    run.assert_not_called()


def test_current_remote_digest_before_run_does_not_install(ports, team):
    a = {"host": "alpha", "path": "clone", "suite": "tests", "toolchain": ["echo toolchain"]}
    digest = hashlib.sha256(REMOTE_CHECK.encode()).hexdigest()
    replies = [SimpleNamespace(stdout=digest + "\n", returncode=0, stderr=""),
               SimpleNamespace(stdout='{"hash":"hash","result":"pass"}', returncode=0, stderr="")]
    ssh = Mock(side_effect=replies)
    with patch.object(check, "toolchain_fp", return_value="fp"), \
            patch.object(check, "ssh", ssh), patch.object(install, "ssh", ssh), \
            patch.object(install, "install_land_check") as write:
        result = check.check_at(ports, team, a, "hash", "validation")
    assert result["result"] == "pass"
    write.assert_not_called()
    assert ssh.call_args_list[0] == call(ports, a, "shasum -a 256 ~/bin/land-check 2>/dev/null | cut -c1-64", timeout=60)
    assert len(ssh.call_args_list) == 2
    assert "land-check hash" in ssh.call_args_list[1].args[2]


def test_remote_stale_install_success_runs_current_script(ports, team):
    a = {"host": "alpha", "path": "clone", "suite": "tests", "toolchain": ["echo toolchain"]}
    replies = [SimpleNamespace(stdout="old\n", returncode=0, stderr=""),
               SimpleNamespace(stdout=".git\n", returncode=0, stderr=""),
               SimpleNamespace(stdout="", returncode=0, stderr=""),
               SimpleNamespace(stdout='{"hash":"hash","result":"pass"}', returncode=0, stderr="")]
    ssh = Mock(side_effect=replies)
    with patch.object(check, "toolchain_fp", return_value="fp"), \
            patch.object(check, "ssh", ssh), patch.object(install, "ssh", ssh):
        result = check.check_at(ports, team, a, "hash", "validation")
    assert result["result"] == "pass"
    assert len(ssh.call_args_list) == 4
    assert "cat > ~/bin/land-check.new" in ssh.call_args_list[1].args[2]
    assert ssh.call_args_list[1].kwargs == {"timeout": 60, "input": REMOTE_CHECK}
    assert "~/bin/land-check hash" in ssh.call_args_list[-1].args[2]


def test_remote_stale_install_failure_records_toolchain_without_running(ports, team):
    a = {"host": "alpha", "path": "clone", "suite": "tests", "toolchain": ["echo toolchain"]}
    replies = [SimpleNamespace(stdout="old\n", returncode=0, stderr=""),
               SimpleNamespace(stdout="", returncode=255, stderr="ssh: connect to host alpha port 22: No route to host")]
    ssh = Mock(side_effect=replies)
    with patch.object(check, "toolchain_fp", return_value="fp"), \
            patch.object(check, "ssh", ssh), patch.object(install, "ssh", ssh):
        result = check.check_at(ports, team, a, "hash", "validation")
    assert result["hash"] == "hash" and result["result"] == "toolchain" and result["time"] == "now"
    assert all(s in result["detail"] for s in ("stale", "No route to host", "alpha-install"))
    assert all("land-check hash" not in c.args[2] for c in ssh.call_args_list)


def test_install_timeout_returns_error(ports, team):
    a = {"host": "alpha", "path": "clone"}
    with patch.object(install, "ssh", side_effect=ProcessError("ssh timed out after 60 seconds", timeout=60)):
        error = install.install_land_check(ports, team, a)
    assert isinstance(error, str) and error and ("60" in error or "timeout" in error.lower() or "timed out" in error.lower())


def test_alpha_install_reports_install_error(ports, team, capsys):
    a = {"host": "alpha", "path": "clone", "suite": "tests"}
    with patch.object(install, "alpha_cfg", return_value=a), \
            patch.object(install, "install_land_check", return_value="install broke"), pytest.raises(SystemExit) as exc:
        install.cmd_alpha_install(ports, team, SimpleNamespace())
    assert exc.value.code == 5
    assert capsys.readouterr().err == "alpha-install failed: install broke\n"


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, check, 'git', 'now')
    isolate(monkeypatch, install, 'git', 'root_links')


def test_missing_local_clone_installs_check_atomically(ports, team):
    clone = ports.root / "validate"
    ports.exclude = Mock()

    def create(repo, *args, check):
        assert repo == team.repo and not check
        assert args == ("clone", "-q", "--shared", "--no-checkout", str(repo), str(clone))
        ports.files.ensure_folder(clone / ".git")
        return SimpleNamespace(returncode=0)

    ports.git = create
    assert install.install_land_check(ports, team, dict(local=True, path=str(clone))) is None
    assert ports.files.read_text(clone / ".git/land-check") == REMOTE_CHECK
    assert not ports.files.exists(clone / ".git/land-check.new")
    ports.exclude.assert_called_once_with([clone])


def test_installed_check_cleans_bytecode_but_keeps_inputs_and_builds(ports, team):
    clone = ports.root / "clone"
    ports.files.ensure_folder(clone / ".git")
    install.ensure_land_check(ports, team, {"local": True, "path": str(clone)})
    script = ports.files.read_text(clone / ".git/land-check")
    setup, suite = script.split('sh -c "$suite" > "$log"', 1)
    assert 'for k in $LAND_KEEP; do keep="$keep -e $k"; done' in setup
    assert 'build="-e cargo-target -e target -e .build -e .codegraph -e node_modules"' in setup
    assert "export PYTHONDONTWRITEBYTECODE=1\n" in setup
    assert "git clean -q -fd $build $keep &&" in setup
    assert "git clean -q -fdx $build -e DerivedData $keep -- ':(glob)**/__pycache__/' ':(glob)**/*.pyc'" in setup
    assert suite.startswith(" 2>&1 & pid=$!")


def test_installed_check_resets_child_signals_before_replacing_process(ports, team):
    import shlex

    clone = ports.root / "clone"
    ports.files.ensure_folder(clone / ".git")
    install.ensure_land_check(ports, team, {"local": True, "path": str(clone)})
    script = ports.files.read_text(clone / ".git/land-check")
    launch = next(line for line in script.replace("\\\n", "").splitlines() if 'sh -c "$suite" > "$log"' in line)
    python, flag, program, *command = shlex.split(launch)
    assert (python, flag) == ("python3", "-c")
    assert command[:3] == ["sh", "-c", "$suite"]
    assert program.split("; ")[1:] == [
        "[signal.signal(s, signal.SIG_DFL) for s in (signal.SIGINT, signal.SIGPIPE, signal.SIGXFSZ)]",
        "os.execvp(sys.argv[1], sys.argv[1:])",
    ]
