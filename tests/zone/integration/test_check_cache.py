# codechi:test zit
"""Check cache identity, group selection, and could-not-run refusals."""
import json
import shlex

import pytest
from dan.model.process import Result
from dan.zone.check_could_not_run import CHECK_COULD_NOT_RUN
from dan.zone.cmd_check import cmd_check
from dan.zone.guard_run import guard_run
from dan.zone.run_check import run_check


@pytest.mark.parametrize("steps,expected_codes,expected_runs", [
    pytest.param([("a", "pk/A", None, None), ("b", "pk/A", None, None)], [0, 1], ["a|pk/A|unit", "b|pk/A|unit"],
                 id="changed-command"),
    pytest.param([("a", "pk/A", None, None)] * 2, [0, 0], ["a|pk/A|unit"], id="same-command"),
    pytest.param([("a-broken", "pk/A", None, None), ("upgrade", "pk/A", None, None)], [0, 1],
                 ["a|pk/A|unit"], id="earlier-checker-not-reused"),
    pytest.param([("b", "pk/A", None, None), ("legacy", "pk/A", None, None)], [1, 1], ["b|pk/A|unit", "b|pk/A|unit"],
                 id="legacy-no-command"),
    pytest.param([("a", d, None, None) for d in ("pk/A", "pk/B", "pk/A", "pk/B", "edit")], [0, 0, 0, 0, 0],
                 ["a|pk/A|unit", "a|pk/B|unit", "a|pk/A|unit"], id="scopes-and-tree"),
    pytest.param([("b", "pk/A", None, None)] * 2, [1, 1], ["b|pk/A|unit", "b|pk/A|unit"], id="failed-not-reused"),
    pytest.param([("a", "pk/A", g, None) for g in (None, None, "integration", "integration", None)], [0, 0, 0, 0, 0],
                 ["a|pk/A|unit", "a|pk/A|integration"], id="unit-to-integration"),
    pytest.param([("a", "pk/A", g, None) for g in ("integration", None)], [0, 0],
                 ["a|pk/A|integration", "a|pk/A|unit"], id="integration-to-unit"),
    pytest.param([("a", "pk/A", None, "integration")], [0], ["a|pk/A|integration"], id="run-group-default"),
    pytest.param([("a", "pk/A", "unit", "integration")], [0], ["a|pk/A|unit"], id="caller-group-kept"),
])
def test_check_cache(checkout, tmp_path, steps, expected_codes, expected_runs):
    """Each step: (check script, DIR, GROUP, CODETEAM_TEST_GROUP); None sets neither, so the check gets the run's
    group (CODETEAM_TEST_GROUP, else unit), and a caller's GROUP is kept. "legacy" reruns b after its saved result
    is rewritten as a clean one with no command (a guard file from before commands were kept); DIR "edit" changes
    pk/A/test_a.py and checks pk/A. "a-broken" checks a syntax error with a; "upgrade" replaces a in place
    with a Python syntax checker and checks the unchanged tree."""
    p = checkout.ports
    repo, env = p.cwd, p.env
    log = []
    for name, status in (("a", 0), ("b", 1)):
        p.files.write_atomic(tmp_path / name, str(status))

    def check(call):
        script = shlex.split(call.argv[2])[0]
        source = p.files.read_text(script)
        if source == "python":
            name = call.argv[4] + "/test_a.py"
            try:
                compile(checkout.read(name), name, "exec")
            except SyntaxError as exc:
                return 0, Result(1, stderr=f"{name}: {exc}".encode())
            return 0, Result(0)
        log.append("|".join([script.rsplit("/", 1)[-1], call.env["DIR"], call.env.get("GROUP", "unset")]))
        return 0, Result(int(source))

    p.proc.programs["sh"] = check
    codes = []
    for (name, directory, group, test_group), expected_code in zip(steps, expected_codes):
        if name == "a-broken":
            checkout.write("pk/A/test_a.py", "def broken(:\n")
        if name == "upgrade":
            p.files.write_atomic(tmp_path / "a", "python")
        if name == "legacy":
            guards = repo / ".git/codeteam-test-guards.json"
            state = json.loads(p.files.read_text(guards))
            state["checks"]["pk/A"]["ok"] = True
            del state["checks"]["pk/A"]["cmd"]
            p.files.write_atomic(guards, json.dumps(state))
            name = "b"
        if directory == "edit":
            checkout.write("pk/A/test_a.py", "changed\n")
            directory = "pk/A"
        env["ZONE_CHECK_CMD"] = str(tmp_path / ("a" if name in ("a-broken", "upgrade") else name))
        if test_group is None:
            env.pop("CODETEAM_TEST_GROUP", None)
        else:
            env["CODETEAM_TEST_GROUP"] = test_group
        result = checkout.run(cmd_check, directory, group=group)
        codes.append(result.returncode)
        assert ("zone-check: clean" if expected_code == 0 else "zone-check: FAILS") in result.stdout
        if name == "upgrade":
            assert "pk/A/test_a.py" in result.stdout
    assert codes == expected_codes
    assert log == expected_runs
    if ("a", "edit", None, None) in steps:
        # The check on the changed tree drops every other scope's cached result: only pk/A's is kept.
        assert set(json.loads(checkout.read(".git/codeteam-test-guards.json"))["checks"]) == {"pk/A"}


def test_check_shows_quoted_path(checkout):
    checkout.ports.proc.programs["sh"] = lambda call: (0, Result(0))
    checkout.ports.env["ZONE_CHECK_CMD"] = "true"
    result = checkout.run(cmd_check, "pkg space")
    assert result.returncode == 0, result.stderr
    assert "zone-check: clean (true 'pkg space')" in result.stdout.splitlines()


@pytest.mark.parametrize("observation", ["refusal", "cache", "status", "check-cli"])
def test_check_exit_five_could_not_run(checkout, observation):
    p, repo = checkout.ports, checkout.root
    p.env.update(CODETEAM_TEST_GROUP="unit", ZONE_CHECK_CMD="check-five")
    p.proc.programs["sh"] = lambda call: (0, Result(5, b"last-out\n", b"last-err\n"))
    if observation == "check-cli":
        result = checkout.run(cmd_check, "pk/A")
        assert result.returncode == 7
        assert "zone-check: could not run (" in result.stdout
        assert "FAILS" not in result.stdout
        assert "last-out" in result.stdout
        assert "last-err" in result.stdout
        return
    refusal = guard_run(repo, "one pk/A", "tree", False, ports=p)
    if observation == "refusal":
        assert refusal is not None and "REFUSED" in refusal
        assert "could not run" in refusal
        assert "fails on this code" not in refusal
        assert "last-out" in refusal and "last-err" in refusal
    elif observation == "cache":
        assert "pk/A" not in json.loads(checkout.read(".git/codeteam-test-guards.json"))["checks"]
    else:
        ok, _, _ = run_check(repo, "pk/A", "tree", {}, ports=p)
        assert ok is CHECK_COULD_NOT_RUN


def test_checker_identity_unreadable_file(zone_ports, tmp_path, monkeypatch):
    from dan.zone.checker_identity import checker_identity

    files = zone_ports.files
    secret = tmp_path / "secret"
    files.write_atomic(secret, "secret contents")
    readable = checker_identity(tmp_path, "cat secret", ports=zone_ports)
    before = files.info(secret)
    files.write_atomic(secret, "public contents")
    after = files.info(secret)
    assert (before.size, before.mtime_ns) == (after.size, after.mtime_ns)
    rewritten = checker_identity(tmp_path, "cat secret", ports=zone_ports)
    assert rewritten != readable
    read = files.read_bytes

    def denied(path, **options):
        if path == secret:
            raise PermissionError(str(secret))
        return read(path, **options)

    monkeypatch.setattr(files, "read_bytes", denied)
    unreadable = checker_identity(tmp_path, "cat secret", ports=zone_ports)
    files.remove(secret)
    deleted = checker_identity(tmp_path, "cat secret", ports=zone_ports)
    assert len(unreadable) == 64 and all(c in "0123456789abcdef" for c in unreadable)
    assert unreadable != deleted
    assert unreadable != readable
